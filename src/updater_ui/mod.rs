mod layout;
mod paint;
mod restart;
mod window;
mod workers;

pub(crate) use layout::{restart_all_stale, restart_component};
pub(crate) use window::run;

pub(crate) fn title() -> &'static str {
    winrust_common::tables::extra("WinRust Updater", "WinRust Updater")
}
