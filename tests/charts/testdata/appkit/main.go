// Disposable cluster fixture. No listeners or dependencies in the default mode.
package main

import (
	"context"
	"log"
	"net/http"
	"os"
	"testing/fstest"

	"github.com/karma-git/appkit-go/appkit"
	"github.com/karma-git/appkit-go/appkit/config"
	"github.com/karma-git/appkit-go/appkit/httpserver"
	"github.com/karma-git/appkit-go/appkit/obs"
	"github.com/karma-git/appkit-go/appkit/postgres"
)

func main() {
	l := config.NewLoader()
	base := config.LoadBase(l, "smoke")
	app := appkit.New(appkit.Options{
		Name: base.ServiceName, ShutdownTimeout: base.ShutdownTimeout, ShutdownDelay: base.ShutdownDelay,
	})
	switch {
	case len(os.Args) > 1 && os.Args[1] == "migrate":
		files := fstest.MapFS{
			"001_fixture.sql": {Data: []byte("-- +goose Up\nCREATE TABLE fixture (id int);")},
		}
		if os.Getenv("BREAK_MIGRATION") == "true" {
			files["002_failure.sql"] = &fstest.MapFile{Data: []byte("-- +goose Up\nSELECT 1/0;")}
		}
		app.RegisterMigrator(postgres.NewMigrator(l.RequiredSecret("POSTGRES_DSN"), files))
	case os.Getenv("WEB") == "true":
		path := os.Getenv("TOKEN_FILE")
		info, err := os.Stat(path)
		if err != nil || os.Getuid() == 0 || l.RequiredSecret("TOKEN") != "fixture" {
			log.Fatal("non-root secret read failed")
		}
		if file, err := os.OpenFile(path, os.O_WRONLY, 0); err == nil {
			file.Close()
			log.Fatal("unexpected writable secret")
		}
		log.Printf("read-only secret verified uid=%d mode=%#o", os.Getuid(), info.Mode().Perm())
		mux := http.NewServeMux()
		mux.HandleFunc("GET /ping", func(w http.ResponseWriter, _ *http.Request) {
			w.WriteHeader(http.StatusNoContent)
		})
		server, err := httpserver.NewServer(httpserver.ServerConfig{Addr: base.HTTPAddr, Handler: mux})
		if err != nil {
			log.Fatal("invalid HTTP config")
		}
		app.Register(obs.NewAdminServer(obs.AdminConfig{
			Addr: base.AdminAddr, Readiness: app.CheckReadiness,
		}), server)
	}
	if l.Err() != nil {
		log.Fatal("invalid configuration")
	}
	if err := app.RunCLI(context.Background(), os.Args[1:]); err != nil {
		log.Fatal("RunCLI failed")
	}
	log.Print("RunCLI exited cleanly")
}
