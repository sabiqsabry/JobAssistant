from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from app.config import OUTPUTS_DIR
from app.models import ApplyProfile, GuidedApplyResult, Job


class ApplyRunner:
    def __init__(self):
        self._playwright_error = None
        try:
            from playwright.sync_api import sync_playwright  # type: ignore

            self.sync_playwright = sync_playwright
        except Exception as exc:  # pragma: no cover - import guard
            self.sync_playwright = None
            self._playwright_error = str(exc)

    @property
    def ready(self) -> bool:
        return self.sync_playwright is not None

    def run(
        self,
        session_id: str,
        jobs: list[Job],
        profile: ApplyProfile,
        mode: str,
        cv_map: dict[str, str],
    ) -> GuidedApplyResult:
        if not self.ready:
            raise RuntimeError(
                "Playwright is not installed. Run: pip install playwright && python -m playwright install chromium. "
                f"Import error: {self._playwright_error}"
            )

        logs: list[str] = []
        screenshots_dir = OUTPUTS_DIR / session_id / "screenshots"
        screenshots_dir.mkdir(parents=True, exist_ok=True)

        with self.sync_playwright() as p:
            try:
                browser = p.chromium.launch(headless=False)
            except Exception as exc:
                raise RuntimeError(
                    "Playwright browser is missing. Run: python -m playwright install chromium. "
                    f"Launch error: {exc}"
                ) from exc
            context = browser.new_context()

            for idx, job in enumerate(jobs, start=1):
                page = context.new_page()
                logs.append(f"[{idx}] Opening {job.apply_url}")
                try:
                    page.goto(str(job.apply_url), wait_until="domcontentloaded", timeout=45000)

                    if mode == "autofill":
                        self._autofill_common_fields(page, profile, logs)
                        cv_path = cv_map.get(job.id)
                        if cv_path:
                            self._try_upload_cv(page, Path(cv_path), logs)

                    shot = screenshots_dir / f"{idx:02d}-{job.id}.png"
                    page.screenshot(path=str(shot), full_page=True)
                    logs.append(f"[{idx}] Screenshot saved: {shot.name}")

                    # Safety guard: never submit forms automatically.
                    logs.append(f"[{idx}] Paused for manual review. No submit action executed.")
                except Exception as exc:
                    logs.append(f"[{idx}] Failed: {exc}")
                finally:
                    page.close()

            browser.close()

        return GuidedApplyResult(
            started_at=datetime.now(timezone.utc),
            session_id=session_id,
            mode=mode,
            processed_jobs=len(jobs),
            logs=logs,
        )

    @staticmethod
    def _autofill_common_fields(page, profile: ApplyProfile, logs: list[str]) -> None:
        fields = [
            ("input[name*='name' i], input[id*='name' i]", profile.full_name),
            ("input[type='email'], input[name*='email' i], input[id*='email' i]", profile.email),
            ("input[type='tel'], input[name*='phone' i], input[id*='phone' i]", profile.phone),
            ("input[name*='linkedin' i], input[id*='linkedin' i]", profile.linkedin),
            ("input[name*='portfolio' i], input[id*='portfolio' i], input[name*='website' i]", profile.portfolio),
        ]
        for selector, value in fields:
            if not value:
                continue
            locator = page.locator(selector).first
            if locator.count() > 0:
                locator.fill(value)
                logs.append(f"Autofilled selector: {selector}")

    @staticmethod
    def _try_upload_cv(page, cv_file: Path, logs: list[str]) -> None:
        if not cv_file.exists():
            return
        file_input = page.locator("input[type='file']").first
        if file_input.count() > 0:
            file_input.set_input_files(str(cv_file))
            logs.append(f"Uploaded CV file: {cv_file.name}")
