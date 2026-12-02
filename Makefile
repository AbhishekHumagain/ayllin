.PHONY: setup start web test check android
setup:
	uv sync --frozen
	npm ci --prefix apps/web --ignore-scripts
web:
	npm run build --prefix apps/web
start: web
	./scripts/start
check:
	uv run --frozen ruff check apps/api tests scripts ops/hostinger
	uv run --frozen ruff format --check apps/api tests scripts ops/hostinger
	npm run typecheck --prefix apps/web
	npm run format:check --prefix apps/web
test: web
	uv run --frozen pytest -q
	npm test --prefix apps/web
android:
	cd apps/android && ./gradlew assembleDebug lintDebug --console=plain
