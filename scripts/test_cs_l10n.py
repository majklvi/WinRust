import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest
import uuid

from cs_l10n_catalog import collect, format_signature, macro_entries
from cs_l10n_rust import RustSource, quote


SPEC = importlib.util.spec_from_file_location('check_cs', Path(__file__).with_name('check-cs.py'))
CHECK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(CHECK)


class CzechLocalization(unittest.TestCase):
    def setUp(self):
        self.root = Path(tempfile.gettempdir()).resolve() / f'winrust-cs-l10n-{uuid.uuid4().hex}'
        self.root.mkdir()
        self.addCleanup(shutil.rmtree, self.root)

    def write(self, name, source):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(source.encode('utf-8'))
        return path

    def translation(self, english, czech):
        _, entries = collect(self.root)
        row, = [dict(item.row) for item in entries if item.row['en'] == english]
        row['cs'] = czech
        return {'schema': CHECK.SCHEMA, 'entries': [row]}

    def plan(self, catalog):
        sources, entries = collect(self.root)
        return sources, *CHECK.planned_edits(sources, entries, catalog)

    def test_extracts_rust_literals_and_ignores_comments_and_tests(self):
        source = r'''
// t!("no", "line comment")
/* /* t!("no", "nested comment"); */ t!("no", "outer comment") */
#[cfg(test)]
mod tests { fn label() { t!("no", "test fixture"); } }
#[test]
fn sample() { t!("no", "unit test"); }
fn caption<'a>() {
    let c = '\'';
    let b = b'{';
    let _: &'a str = t!("да", r###"It's // text with "quotes" and )]"###, ja: "はい");
    tf!(
        "Файлов: {n} \u{2026}\t{}",
        "Files: {n} \u{2026}\t{}",
        zh: "文件：{n} \u{2026}\t{}",
        wrap::<A, B>((a, b), || format!("{}", "one")),
    );
    t!("Пример", "First\
        second");
}
'''
        self.write('plugins/demo/src/main.rs', source)
        self.write('plugins/demo/src/main_tests.rs', 't!("no", "fixture")')
        self.write('plugins/demo/tests/suite.rs', 't!("no", "integration test")')
        _, entries = collect(self.root)
        rows = [item.row for item in entries]
        self.assertEqual([row['en'] for row in rows], [
            'It\'s // text with "quotes" and )]', 'Files: {n} …\t{}', 'Firstsecond',
        ])
        self.assertTrue(all(row['context'] == 'caption' for row in rows))
        self.assertEqual(rows[1]['format'], {'implicit': ['{}'], 'other': ['{n}']})

    def test_repeated_string_in_different_contexts_gets_different_identity(self):
        path = self.write('src/main.rs', 'fn folder() { t!("Открыть", "Open"); }\n'
                                        'fn state() { t!("Открыть", "Open"); }')
        _, entries = collect(self.root)
        original = [item.row['id'] for item in entries]
        self.assertEqual(len(set(original)), 2)
        self.write('src/main.rs', '// unrelated line\n' + path.read_text(encoding='utf-8'))
        _, entries = collect(self.root)
        self.assertEqual([item.row['id'] for item in entries], original)

    def test_import_rejects_reordered_equal_labels_in_one_function(self):
        cases = [
            ('src/demo.rs', 't!("Открыть", "Open", cs: "Otevřít")'),
            ('plugins/view-bar-spotify/src/main.rs', 't("Open", "Abrir")'),
        ]
        for path, label in cases:
            with self.subTest(path=path):
                file = f'file_menu({label});'
                connection = f'connection_menu({label});'
                original = f'fn menus() {{ {file} {connection} }}'
                self.write(path, original)
                _, entries = collect(self.root)
                row = next(dict(item.row, cs='Otevřít soubor') for item in entries if item.row['path'] == path)
                catalog = {'schema': CHECK.SCHEMA, 'entries': [row]}

                self.write(path, f'fn menus() {{ {connection} {file} }}')
                with self.assertRaisesRegex(ValueError, 'source changed'):
                    self.plan(catalog)

                self.write(path, '// Unrelated comment\n' + original)
                sources, updated, count = self.plan(catalog)
                self.assertEqual(count, 1)
                CHECK.apply_edits(self.root, sources, updated)
                self.assertEqual(self.plan(catalog)[1:], ({}, 0))

    def test_import_only_inserts_czech_and_preserves_line_endings(self):
        path = self.write('src/main.rs', '\ufefffn label() {\r\n    t!("Привет", "Hello", /* keep */ ja: "やあ");\r\n}\r\n')
        catalog = self.translation('Hello', 'Dobrý den')
        sources, updated, count = self.plan(catalog)
        self.assertEqual(count, 1)
        self.assertNotIn('Dobrý den', path.read_text(encoding='utf-8'))
        CHECK.apply_edits(self.root, sources, updated)
        self.assertEqual(path.read_bytes(), sources['src/main.rs']
                         .replace('"Hello"', '"Hello", cs: "Dobrý den"').encode('utf-8'))
        self.assertEqual(self.plan(catalog)[1:], ({}, 0))

    def test_rejects_changed_translation_upstream_and_placeholder_errors(self):
        original = 'fn label() { tf!("Файл {}", "File {}", ja: "ファイル {}", name); }'
        self.write('src/main.rs', original)
        catalog = self.translation('File {}', 'Soubor {}')
        self.write('src/main.rs', original.replace('name', 'another'))
        with self.assertRaisesRegex(ValueError, 'source changed'):
            self.plan(catalog)
        self.write('src/main.rs', original.replace('ja:', 'cs: "Položka {}", ja:'))
        with self.assertRaisesRegex(ValueError, 'Czech text changed'):
            self.plan(catalog)
        self.write('src/main.rs', original)
        catalog['entries'][0]['cs'] = 'Soubor {name}'
        with self.assertRaisesRegex(ValueError, 'format fields'):
            self.plan(catalog)

    def test_import_of_nested_macros_can_be_repeated(self):
        self.write('src/main.rs', 'tf!("Открыть {}", "Open {}", t!("файл", "file"));')
        outer = self.translation('Open {}', 'Otevřít {}')
        inner = self.translation('file', 'soubor')
        outer['entries'].extend(inner['entries'])
        sources, updated, count = self.plan(outer)
        self.assertEqual(count, 2)
        CHECK.apply_edits(self.root, sources, updated)
        self.assertEqual(self.plan(outer)[1:], ({}, 0))

    def test_widget_import_keeps_portuguese_and_menu_actions(self):
        source = 'const SCENERIES: &[(&str, &str, Scene)] = &[("Picture", "Imagem", Scene::Image)];\n'
        source += 'const TITLES: &[(&str, &str, Fx)] = &[("Off", "Desligado", Fx::Off)];\n'
        source += 'fn title() -> &str { t("Options", "Opções") }'
        self.write('plugins/view-bar-spotify/src/widget.rs', source)
        catalog = self.translation('Picture', 'Obrázek')
        catalog['entries'].extend(self.translation('Options', 'Možnosti')['entries'])
        sources, updated, count = self.plan(catalog)
        self.assertEqual(count, 2)
        self.assertIn('"Imagem", "Obrázek", Scene::Image', updated['plugins/view-bar-spotify/src/widget.rs'])
        CHECK.apply_edits(self.root, sources, updated)
        self.assertEqual(self.plan(catalog)[1:], ({}, 0))

    def test_widget_does_not_insert_a_label_before_an_existing_czech_expression(self):
        self.write('plugins/view-bar-spotify/src/widget.rs', '''
            const SCENERIES: &[(&str, &str, &str, Scenery)] =
                &[("Picture", "Imagem", picture_label(), Scenery::Image)];
            const TITLES: &[(&str, &str, &str, TitleFx)] =
                &[("Off", "Desligado", "Vypnuto", TitleFx::Off)];
            fn title() -> &str { t("Options", "Opções", options_label()) }
        ''')
        for english, czech in [('Options', 'Možnosti'), ('Picture', 'Obrázek')]:
            with self.subTest(english=english):
                catalog = self.translation(english, czech)
                self.assertEqual(catalog['entries'][0]['status'], 'review')
                with self.assertRaisesRegex(ValueError, 'unsupported translation edit'):
                    self.plan(catalog)

    def test_widget_keeps_generic_czech_expressions_read_only(self):
        self.write('plugins/view-bar-spotify/src/main.rs', '''
            fn title() -> &'static str {
                t("Options", "Opções", label::<Vec<Result<(), ()>>, fn() -> ()>())
            }
            fn volume() -> &'static str {
                t("Volume", "Volume", <Label<(), ()> as Localize>::text())
            }
        ''')
        for english, czech in [('Options', 'Možnosti'), ('Volume', 'Hlasitost')]:
            with self.subTest(english=english):
                catalog = self.translation(english, czech)
                self.assertEqual(catalog['entries'][0]['status'], 'review')
                with self.assertRaisesRegex(ValueError, 'unsupported translation edit'):
                    self.plan(catalog)

    def test_widget_keeps_qualified_paths_in_conditions_read_only(self):
        conditions = [
            '<Label<(), ()> as Localize>::ENABLED',
            'ready && <Label<(), ()> as Localize>::ENABLED',
            'ready && !<Label<(), ()> as Localize>::ENABLED',
            'level < <Label<(), ()> as Localize>::LIMIT',
            'level << <Label<(), ()> as Localize>::LIMIT > 0',
            'let Some(_) = <Label<(), ()> as Localize>::OPTION',
        ]
        for condition in conditions:
            with self.subTest(condition=condition):
                self.write('plugins/view-bar-spotify/src/main.rs', f'''
                    fn title(ready: bool, level: u32) -> &'static str {{
                        t("Options", "Opções", if {condition} {{ "Volby" }} else {{ "Možnosti" }})
                    }}
                ''')
                catalog = self.translation('Options', 'Možnosti')
                self.assertEqual(catalog['entries'][0]['status'], 'review')
                with self.assertRaisesRegex(ValueError, 'unsupported translation edit'):
                    self.plan(catalog)

    def test_widget_import_preserves_generic_menu_actions(self):
        source = '''
            const SCENERIES: &[(&str, &str, &str, Scenery)] =
                &[("Picture", "Imagem", "Obrázek", scenery::<(), ()>())];
            const TITLES: &[(&str, &str, TitleFx)] =
                &[("Off", "Desligado", title_fx::<(), ()>())];
        '''
        path = self.write('plugins/view-bar-spotify/src/widget.rs', source)
        catalog = self.translation('Picture', 'Fotografie')
        catalog['entries'].extend(self.translation('Off', 'Vypnuto')['entries'])
        sources, updated, count = self.plan(catalog)
        self.assertEqual(count, 2)
        CHECK.apply_edits(self.root, sources, updated)
        expected = source.replace('"Obrázek"', '"Fotografie"')
        expected = expected.replace('"Desligado", title_fx', '"Desligado", "Vypnuto", title_fx')
        self.assertEqual(path.read_text(encoding='utf-8'), expected)
        self.assertEqual(self.plan(catalog)[1:], ({}, 0))

    def test_widget_import_preserves_qualified_paths_in_conditional_menu_actions(self):
        source = '''
            const SCENERIES: &[(&str, &str, &str, Scenery)] = &[(
                "Picture", "Imagem", "Obrázek",
                if <Label<(), ()> as Localize>::ENABLED { Scenery::Image } else { Scenery::Color },
            )];
            const TITLES: &[(&str, &str, &str, TitleFx)] =
                &[("Off", "Desligado", "Vypnuto", TitleFx::Off)];
        '''
        path = self.write('plugins/view-bar-spotify/src/widget.rs', source)
        catalog = self.translation('Picture', 'Fotografie')
        sources, updated, count = self.plan(catalog)
        self.assertEqual(count, 1)
        CHECK.apply_edits(self.root, sources, updated)
        self.assertEqual(path.read_text(encoding='utf-8'), source.replace('"Obrázek"', '"Fotografie"'))
        self.assertEqual(self.plan(catalog)[1:], ({}, 0))

    def test_argument_split_distinguishes_generic_paths_from_comparisons_and_shifts(self):
        arguments = [
            'left < right',
            'value > ::LIMIT',
            'bits << 1',
            'other > ::LIMIT',
            'bits >> 1',
            'pick::<{ 3 < 4 }, fn() -> u32>()',
            '<Lookup<(), ()> as Localize>::text()',
        ]
        source = 'draw(' + ', '.join(arguments) + ')'
        rust = RustSource(source)
        spans = rust.split(2, rust.ends[1])
        self.assertEqual([source[rust.tokens[a].start:rust.tokens[b - 1].end] for a, b in spans], arguments)

    def test_table_adds_keys_from_live_sources_and_other_languages(self):
        self.write('plugins/topbar/src/emoji.rs', 'const CATS: [(&str, &str); 1] = [("★", "Stars")];')
        self.write('common/src/tables.rs', '''match lang {
            Lang::De => match en { "Other label" => "Andere Bezeichnung", _ => return None },
            Lang::Cs => match en {
                _ => return None,
            },
        }''')
        catalog = self.translation('Stars', 'Hvězdy')
        sources, updated, count = self.plan(catalog)
        self.assertEqual(count, 1)
        self.assertIn('                "Stars" => "Hvězdy",\n', updated['common/src/tables.rs'])
        CHECK.apply_edits(self.root, sources, updated)
        self.assertEqual(self.plan(catalog)[1:], ({}, 0))
        _, rows = collect(self.root)
        self.assertIn('Other label', [item.row['en'] for item in rows])

    def test_table_reports_missing_installed_start_shortcut_labels(self):
        self.write('src/install/tools/apps.rs', '''
            fn st_install() {
                tool_install("rust-settings.exe", &st_dir(), Some("WinRust Settings"));
                tool_install("rs-wallpaper.exe", &st_dir(), None);
            }
            fn ks_install() {
                tool_install("rust-shortcuts.exe", &ks_dir(), Some("WinRust Shortcuts"));
            }
        ''')
        self.write('src/update/mod.rs', 'const UPDATER_LNK: &str = "WinRust Updater";')
        self.write('common/src/tables.rs', '''match lang {
            Lang::Cs => match en {
                _ => return None,
            },
        }''')
        _, entries = collect(self.root)
        statuses = {item.row['en']: item.row['status'] for item in entries}
        self.assertEqual(statuses, {
            'WinRust Settings': 'missing',
            'WinRust Shortcuts': 'missing',
            'WinRust Updater': 'missing',
        })

    def test_shortcut_import_leaves_id_and_default_binding_alone(self):
        labels = ', '.join(['"Открыть"', '"Open"'] + ['"X"'] * 11)
        source = f'actions! {{ Open, "demo.open", Demo, true, (C | S, 0x41), ({labels}); }}'
        self.write('common/src/shortcuts/catalog.rs', source)
        catalog = self.translation('Open', 'Otevřít')
        sources, updated, count = self.plan(catalog)
        self.assertEqual(count, 1)
        self.assertEqual(updated['common/src/shortcuts/catalog.rs'], source.replace(');', ', "Otevřít");'))
        CHECK.apply_edits(self.root, sources, updated)
        self.assertEqual(self.plan(catalog)[1:], ({}, 0))

    def test_format_signatures_and_escaping(self):
        self.assertEqual(format_signature('size {n:>3}, elapsed {0:.1}'), format_signature('{0:.1} s, {n:>3}'))
        self.assertNotEqual(format_signature('{} {:.1} {{x}}'), format_signature('{:.1} {} {{x}}'))
        self.assertNotEqual(format_signature('{:.1}'), format_signature('{:.2}'))
        value = 'Uvozovky: "a" \\ \n\t \x02 č'
        rust = RustSource(quote(value))
        self.assertEqual(rust.value((0, 1)), value)

    def test_import_keeps_flags_shortcuts_and_file_names(self):
        self.write('src/main.rs', 'fn label() { t!("пример", "Run tool.exe --help with Ctrl+R"); }')
        catalog = self.translation('Run tool.exe --help with Ctrl+R', 'Spusťte tool.exe klávesami Ctrl+R')
        with self.assertRaisesRegex(ValueError, 'missing technical text: --help'):
            self.plan(catalog)

    def test_czech_labels_describe_the_undo_action_and_the_remaining_size(self):
        expected = {
            'plugins/topbar/src/fly/menus.rs': {
                'Undo Cascade windows': 'Zrušit kaskádu oken',
                'Undo Show windows stacked': 'Zrušit uspořádání oken nad sebou',
                'Undo Show windows side by side': 'Zrušit uspořádání oken vedle sebe',
            },
            'plugins/rs-du/src/clean/mod.rs': {
                'partially left {} (in use by a program or no rights): {}':
                    'Zůstalo {} (data používá program nebo chybějí oprávnění): {}',
            },
        }
        for path, translations in expected.items():
            with self.subTest(path=path):
                rust = RustSource((CHECK.ROOT / path).read_text(encoding='utf-8'))
                actual = {item.row['en']: item.row['cs'] for item in macro_entries(path, rust)}
                for english, czech in translations.items():
                    self.assertEqual(actual[english], czech)


if __name__ == '__main__':
    unittest.main()
