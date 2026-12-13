// Önlemek istediğimiz konsol penceresi: release (non-debug) derlemede
// Windows GUI alt sistemi kullan.
#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

fn main() {
    zoink_lib::run()
}
