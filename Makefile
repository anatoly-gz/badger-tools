.PHONY: export-all edit clean

export-all: $(patsubst src/%.py,pages/%.html,$(wildcard src/*.py))

pages/%.html: src/%.py
	mkdir -p pages
	uvx marimo export html-wasm "$<" --no-sandbox --mode run --single-file -o "$@"

edit:
	uvx marimo edit --watch --sandbox src

clean:
	rm -rf pages
