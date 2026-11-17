package store

// Store keeps items in memory.
type Store struct {
	items []string
}

// New creates an empty Store.
func New() *Store {
	return &Store{}
}

// All returns every item.
func (s *Store) All() []string {
	return s.items
}
