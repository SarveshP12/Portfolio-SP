package main

import (
	"log"
	"net/http"
	"os"

	"example.com/demo/store"
	"github.com/gin-gonic/gin"
)

// Server wires HTTP routes to the store.
type Server struct {
	db *store.Store
}

// NewServer builds a Server.
func NewServer() *Server {
	return &Server{db: store.New()}
}

func (s *Server) listItems(c *gin.Context) {
	c.JSON(http.StatusOK, s.db.All())
}

func main() {
	srv := NewServer()
	r := gin.Default()
	r.GET("/items", srv.listItems)
	http.HandleFunc("/health", health)
	log.Fatal(r.Run(":" + os.Getenv("PORT")))
}

func health(w http.ResponseWriter, r *http.Request) {
	w.WriteHeader(http.StatusOK)
}
