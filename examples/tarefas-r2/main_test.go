package main

import (
	"encoding/json"
	"fmt"
	"net/http/httptest"
	"net/url"
	"strings"
	"testing"
)

func TestAcceptance(t *testing.T) {
	h := handler()
	call := func(method, path, body string, code int) string {
		t.Helper()
		w := httptest.NewRecorder()
		h.ServeHTTP(w, httptest.NewRequest(method, path, strings.NewReader(body)))
		if w.Code != code {
			t.Fatalf("%s %s: got %d want %d: %s", method, path, w.Code, code, w.Body.String())
		}
		return w.Body.String()
	}
	if strings.TrimSpace(call("GET", spec.Endpoint, "", 200)) != "[]" {
		t.Fatal("initial collection")
	}
	sample := map[string]any{}
	for _, f := range spec.Fields {
		switch f.Type {
		case "string":
			sample[f.Name] = "Exemplo"
		case "number":
			sample[f.Name] = 12.5
		case "boolean":
			sample[f.Name] = true
		}
	}
	payload, _ := json.Marshal(sample)
	var created map[string]any
	json.Unmarshal([]byte(call("POST", spec.Endpoint, string(payload), 201)), &created)
	if created["id"] != float64(1) {
		t.Fatal("missing id")
	}
	var rows []map[string]any
	json.Unmarshal([]byte(call("GET", spec.Endpoint, "", 200)), &rows)
	if len(rows) != 1 {
		t.Fatal("not stored")
	}
	for k, v := range sample {
		if rows[0][k] != v {
			t.Fatalf("field %s not preserved", k)
		}
	}
	call("POST", spec.Endpoint, "{", 400)
	call("POST", spec.Endpoint, "null", 400)
	call("POST", spec.Endpoint, string(payload)+" {}", 400)
	call("POST", spec.Endpoint, `{"unexpected":1}`, 400)
	for _, f := range spec.Fields {
		wrong := map[string]any{}
		for k, v := range sample {
			wrong[k] = v
		}
		wrong[f.Name] = []any{1}
		b, _ := json.Marshal(wrong)
		call("POST", spec.Endpoint, string(b), 400)
		if f.Required {
			delete(wrong, f.Name)
			b, _ = json.Marshal(wrong)
			call("POST", spec.Endpoint, string(b), 400)
		}
	}
	call("DELETE", spec.Endpoint, "", 405)
	for _, f := range spec.Filters {
		json.Unmarshal([]byte(call("GET", spec.Endpoint+"?"+f+"="+url.QueryEscape(fmt.Sprint(sample[f])), "", 200)), &rows)
		if len(rows) != 1 {
			t.Fatal("filter lost matching row")
		}
		if strings.TrimSpace(call("GET", spec.Endpoint+"?"+f+"=absent", "", 200)) != "[]" {
			t.Fatal("filter ignored")
		}
	}
	call("GET", spec.Endpoint+"?unknown=x", "", 400)
	if !strings.Contains(call("GET", "/", "", 200), "app.js") {
		t.Fatal("HTML missing consumer")
	}
	call("GET", "/app.js", "", 200)
}
