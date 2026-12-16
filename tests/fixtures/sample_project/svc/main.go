// Server HTTP kecil untuk pengguna.
package main

import (
	"fmt"
	"net/http"

	"github.com/gin-gonic/gin"
)

// Version adalah versi layanan.
const Version = "1.0"

var apiKey = "SECRET-KEY"

// User adalah data pengguna.
type User struct {
	ID   int    `json:"id"`
	Name string `json:"name"`
}

// Store menyimpan pengguna.
type Store interface {
	Get(id int) (*User, error)
}

// NewUser membuat pengguna baru.
func NewUser(name string) *User {
	return &User{Name: name}
}

func (u *User) Greet(prefix string) string {
	return fmt.Sprintf("%s %s", prefix, u.Name)
}

func fetch() {
	http.Get("https://api.example.org/v1/ping")
}

func main() {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /users/{id}", getUser)
	r := gin.Default()
	r.POST("/login", login)
	fmt.Println(NewUser("a").Greet("hi"))
}
