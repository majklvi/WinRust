//! Exercise the Czech UI language with an isolated language file.
#![cfg(debug_assertions)]

use std::{env, fs, process::Command};
use winrust_common::{Lang, lang, reload_lang, shortcuts::{Action, ALL, MOD_ALT}, tables};

#[test]
fn czech_language_switch() {
    let root = env::temp_dir().join(format!("winrust-cs-{}", std::process::id()));
    let dir = root.join("WinRust");
    fs::create_dir_all(&dir).unwrap();
    let status = Command::new(env::current_exe().unwrap())
        .args(["--ignored", "--exact", "isolated_language"])
        .env("WINRUST_TEST_ROOT", &root)
        .status().unwrap();
    fs::remove_dir_all(&root).unwrap();
    assert!(status.success());
}

#[test]
#[ignore = "run with an isolated language file from the parent test"]
fn isolated_language() {
    let root = std::path::PathBuf::from(env::var_os("WINRUST_TEST_ROOT").unwrap());
    for (tag, want, label, notepad) in [
        ("en", Lang::En, "Open search", "WinRust Notepad"),
        ("\u{feff}cs-CZ\r\n", Lang::Cs, "Otevřít vyhledávání", "WinRust Poznámkový blok"),
        ("ru", Lang::Ru, "Открыть поиск", "WinRust Notepad"),
    ] {
        fs::write(root.join("WinRust/lang.txt"), tag).unwrap();
        reload_lang();
        assert_eq!(lang(), want);
        assert_eq!(Action::SearchOpen.id(), "search.open");
        assert!(Action::SearchOpen.default().matches(MOD_ALT, 0x20));
        assert_eq!(Action::SearchOpen.label(), label);
        assert_eq!(tables::start_name("WinRust Notepad"), notepad);
        assert_eq!(tables::start_name("My Notepad"), "My Notepad");
        if want == Lang::Cs {
            assert!(ALL.iter().all(|action| !action.label().is_empty()));
            assert_eq!(tables::start_name("WinRust Settings"), "Nastavení WinRust");
            assert_eq!(tables::start_name("WinRust Shortcuts"), "Klávesové zkratky WinRust");
            assert_eq!(tables::start_name("WinRust Updater"), "Aktualizace WinRust");
            assert_eq!(tables::extra("File Explorer", "File Explorer"), "Průzkumník souborů");
            assert_eq!(tables::extra("Task Manager", "Task Manager"), "Správce úloh");
            assert_eq!(tables::text(want, "Unknown label"), None);
        }
    }
}
