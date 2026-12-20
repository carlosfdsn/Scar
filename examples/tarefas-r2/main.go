package main

import (
	"bytes"
	"embed"
	"encoding/json"
	"fmt"
	"io"
	"net"
	"net/http"
	"os"
	"strconv"
	"strings"
	"sync"
	"time"
)

//go:embed index.html app.js style.css
var web embed.FS

type Field struct {
	Name     string `json:"name"`
	Type     string `json:"type"`
	Required bool   `json:"required"`
}
type Spec struct {
	Endpoint string   `json:"endpoint"`
	Fields   []Field  `json:"fields"`
	Filters  []string `json:"filters"`
}

var spec Spec

func init() {
	if err := json.Unmarshal([]byte("{\"name\": \"tarefas\", \"language\": \"go\", \"endpoint\": \"/api/tarefas\", \"title\": \"Minhas tarefas\", \"fields\": [{\"name\": \"titulo\", \"type\": \"string\", \"required\": true}, {\"name\": \"concluida\", \"type\": \"boolean\", \"required\": false}, {\"name\": \"prioridade\", \"type\": \"number\", \"required\": true}], \"filters\": [\"concluida\", \"prioridade\"], \"storage\": \"memory\"}"), &spec); err != nil {
		panic(err)
	}
}
func handler() http.Handler {
	mux := http.NewServeMux()
	var mu sync.Mutex
	rows := []map[string]any{}
	nextID := 1
	mux.HandleFunc(spec.Endpoint, func(w http.ResponseWriter, r *http.Request) {
		w.Header().Set("Content-Type", "application/json; charset=utf-8")
		w.Header().Set("X-Content-Type-Options", "nosniff")
		mu.Lock()
		defer mu.Unlock()
		switch r.Method {
		case "GET":
			result := []map[string]any{}
			for key := range r.URL.Query() {
				valid := false
				for _, f := range spec.Filters {
					if f == key {
						valid = true
					}
				}
				if !valid {
					http.Error(w, "filtro desconhecido", 400)
					return
				}
			}
			for _, row := range rows {
				match := true
				for key, values := range r.URL.Query() {
					if fmt.Sprint(row[key]) != values[0] {
						match = false
					}
				}
				if match {
					result = append(result, row)
				}
			}
			json.NewEncoder(w).Encode(result)
		case "POST":
			var row map[string]any
			d := json.NewDecoder(http.MaxBytesReader(w, r.Body, 65536))
			if err := d.Decode(&row); err != nil || row == nil {
				http.Error(w, "JSON inválido", 400)
				return
			}
			var extra any
			if d.Decode(&extra) != io.EOF {
				http.Error(w, "JSON extra", 400)
				return
			}
			for name := range row {
				valid := false
				for _, f := range spec.Fields {
					if f.Name == name {
						valid = true
					}
				}
				if !valid {
					http.Error(w, "campo desconhecido", 400)
					return
				}
			}
			for _, f := range spec.Fields {
				v, exists := row[f.Name]
				if !exists {
					if f.Required {
						http.Error(w, "campo obrigatório: "+f.Name, 400)
						return
					}
					continue
				}
				valid := false
				switch f.Type {
				case "string":
					v, ok := v.(string)
					valid = ok && strings.TrimSpace(v) != ""
				case "number":
					_, valid = v.(float64)
				case "boolean":
					_, valid = v.(bool)
				}
				if !valid {
					http.Error(w, "tipo inválido: "+f.Name, 400)
					return
				}
			}
			row["id"] = nextID
			nextID++
			rows = append(rows, row)
			w.WriteHeader(http.StatusCreated)
			json.NewEncoder(w).Encode(row)
		default:
			w.Header().Set("Allow", "GET, POST")
			http.Error(w, "método não suportado", 405)
		}
	})
	mux.HandleFunc("/", func(w http.ResponseWriter, r *http.Request) {
		if r.Method != "GET" {
			http.Error(w, "método não suportado", 405)
			return
		}
		file := strings.TrimPrefix(r.URL.Path, "/")
		if file == "" {
			file = "index.html"
		}
		if file != "index.html" && file != "app.js" && file != "style.css" {
			http.NotFound(w, r)
			return
		}
		content, err := web.ReadFile(file)
		if err != nil {
			http.NotFound(w, r)
			return
		}
		http.ServeContent(w, r, file, time.Time{}, bytes.NewReader(content))
	})
	return mux
}
func main() {
	port := os.Getenv("PORT")
	if port == "" {
		port = "8080"
	}
	if n, err := strconv.Atoi(port); err != nil || n < 0 || n > 65535 {
		panic("PORT inválida")
	}
	listener, err := net.Listen("tcp", "127.0.0.1:"+port)
	if err != nil {
		panic(err)
	}
	fmt.Println("API: http://" + listener.Addr().String())
	server := &http.Server{Handler: handler(), ReadHeaderTimeout: 5 * time.Second, ReadTimeout: 10 * time.Second, WriteTimeout: 10 * time.Second}
	if err := server.Serve(listener); err != nil {
		panic(err)
	}
}
