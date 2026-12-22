fn main() {
    if std::env::args().nth(1).as_deref() == Some("--protocol") {
        println!("studkit-1");
        return;
    }
    eprintln!("Expected --protocol");
    std::process::exit(2)
}
