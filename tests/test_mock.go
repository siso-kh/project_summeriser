package main

import "fmt"

// Should be captured: Type declaration (Interface)
type Logger interface {
	Log(message string)
}

// Should be captured: Type declaration (Struct)
type Server struct {
	Port int
	Host string
}

// Should be captured: Method declaration (Receiver method)
func (s *Server) Start() error {
	fmt.Printf("Starting server on %s:%d\n", s.Host, s.Port)
	return nil
}

// Should be captured: Function declaration
func main() {
	srv := Server{Port: 8080, Host: "localhost"}
	srv.Start()
}