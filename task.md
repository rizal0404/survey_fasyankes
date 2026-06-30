# Task Board – Survey Fasyankes

Legend: [ ] todo · [/] in progress · [x] done

- [x] Review current CLI automation flow and environment setup to understand dependencies and entry points.
- [x] Extract reusable automation runner (shared logic for CLI/GUI; structured logging hooks).
- [x] Scaffold PySide6 GUI (file picker, env-backed fields, start button, log output, status bar).
- [x] Connect GUI to automation runner via background worker thread; stream logs/progress/errors; allow cancel.
- [x] Update requirements (pin versions, add PySide6/pyinstaller) and refresh README with GUI + packaging steps.
- [x] Add PyInstaller spec/config and notes for bundling chromedriver/browser or Playwright assets.
- [x] Make runtime paths portable (logs folder near executable, driver resolution when frozen).
- [ ] QA: manual run via CLI + GUI; verify logging, screenshots, and packaging build artifacts.
