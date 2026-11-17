#[derive(Clone, Default)]
pub struct Database {
    items: Vec<String>,
}

impl Database {
    pub fn new() -> Self {
        Database::default()
    }

    pub fn all(&self) -> Vec<String> {
        self.items.clone()
    }
}

#[cfg(test)]
mod tests {
    #[test]
    fn starts_empty() {
        assert!(super::Database::new().all().is_empty());
    }
}
