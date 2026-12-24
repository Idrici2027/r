"""AGENT Z Android UI with local tasks, resume, approval, and safe startup."""

from __future__ import annotations

from pathlib import Path
import os
from traceback import format_exc
from uuid import uuid4

from kivy.app import App
from kivy.core.window import Window
from kivy.logger import Logger
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput

from agentz import (
    AgentController,
    AgentState,
    AuditLog,
    BilingualCodeModel,
    CheckpointStore,
    CheckpointStoreError,
    DecisionEngine,
    ExecutionCheckpointStore,
    ExecutionEngine,
    AccessController,
    Guardrails,
    KnowledgeBase,
    LocalOpenAICompatibleModel,
    Principal,
    Role,
    PersistentMemory,
    RequestExecutor,
    TraceStore,
    ingest_file,
)
from agentz.executor import default_registry_and_executor
from agentz.secure_storage import load_or_create_file_key


APP_TITLE = "Z"
STATUS_TEXT = "وكيل محلي دون شبكة — مهام، استئناف، وموافقة صريحة"


class ZApp(App):
    """Chat UI connected to the durable local agent lifecycle."""

    title = APP_TITLE

    def build(self):
        Window.clearcolor = (0.96, 0.97, 0.99, 1)
        self.history = []
        self.pending_task_id = None
        self.pending_text = ""
        self.pending_prompt = None
        self.approval_decision = None
        self.startup_error = None
        self.guardrails = Guardrails()
        self.access = AccessController(Principal("android-user", Role.USER))

        try:
            self.model = (
                LocalOpenAICompatibleModel()
                if os.environ.get("AGENTZ_LOCAL_MODEL_ENDPOINT")
                else BilingualCodeModel()
            )
            self.controller, self.registry = self._create_controller()
        except Exception as error:  # startup must render a diagnostic instead of exiting
            self.controller = None
            self.registry = None
            self.startup_error = error
            self._write_startup_error(error)

        root = BoxLayout(orientation="vertical", padding=20, spacing=10)
        root.add_widget(self._header())
        self.transcript = GridLayout(cols=1, spacing=8, size_hint_y=None, padding=8)
        self.transcript.bind(minimum_height=self.transcript.setter("height"))
        scroll = ScrollView(size_hint_y=0.53)
        scroll.add_widget(self.transcript)
        root.add_widget(scroll)

        self.status = Label(
            text="خطأ بدء التشغيل / Startup error" if self.startup_error else "جاهز / Ready",
            size_hint_y=None,
            height=46,
            halign="left",
            valign="middle",
        )
        self.status.bind(size=self.status.setter("text_size"))
        root.add_widget(self.status)

        self.input = TextInput(
            hint_text="اكتب طلباً بالعربية أو English",
            multiline=True,
            size_hint_y=0.18,
        )
        root.add_widget(self.input)

        actions = BoxLayout(size_hint_y=None, height=54, spacing=6)
        send = Button(text="إرسال")
        send.bind(on_press=self._submit)
        self.resume_button = Button(text="استئناف")
        self.resume_button.bind(on_press=self._resume_latest)
        self.approve_button = Button(text="موافقة")
        self.approve_button.bind(on_press=self._approve_pending)
        self.reject_button = Button(text="رفض")
        self.reject_button.bind(on_press=self._reject_pending)
        clear = Button(text="مسح", size_hint_x=0.7)
        clear.bind(on_press=self._clear_chat)
        for button in (send, self.resume_button, self.approve_button, self.reject_button, clear):
            actions.add_widget(button)
        root.add_widget(actions)

        if self.startup_error:
            self._append_message(
                "error",
                "تعذر بدء الوكيل بأمان. اضغط استئناف بعد إصلاح البيانات أو أرسل سجل startup.log للدعم.\n"
                + str(self.startup_error),
            )
            self._set_buttons(False)
        else:
            self._append_message("system", STATUS_TEXT)
            self._refresh_task_controls()
        return root

    def _header(self):
        header = BoxLayout(size_hint_y=None, height=58, spacing=10)
        title = Label(text=APP_TITLE, font_size="28sp", size_hint_x=0.25)
        subtitle = Label(text="Local Agent", halign="left", valign="middle")
        subtitle.bind(size=subtitle.setter("text_size"))
        header.add_widget(title)
        header.add_widget(subtitle)
        return header

    def _create_controller(self):
        app_dir = Path(self.user_data_dir)
        app_dir.mkdir(parents=True, exist_ok=True)
        self.app_dir = app_dir
        storage_key = load_or_create_file_key(app_dir / "storage.key")
        self.state_store = CheckpointStore(app_dir / "state.json", encryption_key=storage_key)
        self.execution_store = ExecutionCheckpointStore(
            app_dir / "execution.json", encryption_key=storage_key
        )
        state = None
        try:
            state = self.state_store.load()
        except CheckpointStoreError:
            # Preserve a corrupt file for diagnosis; never make startup fatal.
            corrupt = app_dir / "state.corrupt.json"
            try:
                (app_dir / "state.json").replace(corrupt)
            except OSError:
                pass
            Logger.warning("Z: state checkpoint was corrupt; starting with a fresh state")

        registry, tool_executor = default_registry_and_executor(app_dir / "workspace")
        if hasattr(self.model, "bind_tool_registry"):
            self.model.bind_tool_registry(registry)
        knowledge = KnowledgeBase()
        knowledge_dir = app_dir / "knowledge"
        knowledge_dir.mkdir(parents=True, exist_ok=True)
        for document in sorted(knowledge_dir.iterdir()):
            if document.is_file() and document.suffix.casefold() in {".txt", ".md", ".pdf"}:
                try:
                    ingest_file(knowledge, document, access_tags=("public",))
                except ValueError as error:
                    Logger.warning("Z: could not ingest %s: %s", document.name, error)
        request_executor = RequestExecutor(
            decision=DecisionEngine(),
            execution=ExecutionEngine(),
            registry=registry,
            tool_executor=tool_executor,
            checkpoint_store=self.execution_store,
            audit_log=AuditLog(app_dir / "audit.jsonl"),
        )
        controller = AgentController(
            request_executor=request_executor,
            state=state,
            checkpoint_store=self.state_store,
            memory=PersistentMemory(app_dir / "memory.json", encryption_key=storage_key),
            local_model=self.model,
            guardrails=self.guardrails,
            access=self.access,
            knowledge=knowledge,
            trace_store=TraceStore(app_dir / "traces.jsonl"),
        )
        return controller, registry

    def _submit(self, _button) -> None:
        text = self.input.text.strip()
        if not text:
            self._set_status("يرجى كتابة طلب", "warning")
            return
        if self.controller is None:
            self._set_status("التطبيق غير جاهز — راجع startup.log", "failed")
            return
        input_check = self.guardrails.inspect_input(text)
        if not input_check.allowed:
            self._set_status("تم حجب الطلب لأسباب أمنية", "failed")
            self._append_message("error", ", ".join(input_check.reasons))
            return
        self._append_message("user", text)
        self.input.text = ""
        self.pending_task_id = f"android-{uuid4().hex[:12]}"
        self.pending_text = text
        self.approval_decision = None
        self.pending_prompt = self.model.analyze(text)
        self._run_pending(resume=False)

    def _run_pending(self, *, resume: bool) -> None:
        if not self.pending_task_id:
            return
        self._set_status(
            "استئناف التخطيط والتنفيذ" if resume else "تحليل وتنفيذ المهمة", "executing"
        )
        try:
            report = self.controller.run_autonomous(
                self.pending_text,
                task_id=self.pending_task_id,
                approval=self._approval_gate,
                resume=resume,
            )
            self._render_report(report, self.pending_prompt)
            if report.task.state is AgentState.WAITING_APPROVAL:
                self._set_status("تنتظر موافقتك قبل الأثر الحساس", "warning")
            self._refresh_task_controls()
        except (OSError, PermissionError, ValueError, RuntimeError) as error:
            self._set_status("فشل آمن — لم يعد التطبيق يخرج", "failed")
            self._append_message("error", str(error))
            self._refresh_task_controls()

    def _approval_gate(self, _step) -> bool:
        return self.approval_decision is True

    def _approve_pending(self, _button) -> None:
        if not self.pending_task_id:
            return
        self.approval_decision = True
        self._append_message("system", "تم تسجيل الموافقة؛ سيُستأنف التنفيذ الآن.")
        self._run_pending(resume=True)
        self.approval_decision = None

    def _reject_pending(self, _button) -> None:
        if not self.pending_task_id or self.controller is None:
            return
        try:
            task = self.controller.reject_approval(self.pending_task_id)
            self._append_message("system", f"تم رفض المهمة {task.task_id} ولم تُستدعَ الأداة.")
            self._set_status("تم الرفض بأمان", "failed")
        except (KeyError, ValueError, RuntimeError) as error:
            self._append_message("error", str(error))
        self._refresh_task_controls()

    def _resume_latest(self, _button) -> None:
        if self.controller is None:
            return
        candidates = [
            task
            for task in self.controller.state.tasks()
            if task.state
            in {AgentState.WAITING_APPROVAL, AgentState.EXECUTING, AgentState.PLANNING}
        ]
        if not candidates:
            self._set_status("لا توجد مهمة قابلة للاستئناف", "warning")
            return
        task = candidates[-1]
        self.pending_task_id = task.task_id
        self.pending_text = task.goal
        self.approval_decision = None
        self.pending_prompt = self.model.analyze(task.goal)
        self._run_pending(resume=True)

    def _refresh_task_controls(self) -> None:
        waiting = bool(
            self.controller
            and self.pending_task_id
            and self.controller.state.get_task(self.pending_task_id).state
            is AgentState.WAITING_APPROVAL
        )
        self.approve_button.disabled = not waiting
        self.reject_button.disabled = not waiting
        self.resume_button.disabled = self.controller is None

    def _set_buttons(self, enabled: bool) -> None:
        for button in (self.resume_button, self.approve_button, self.reject_button):
            button.disabled = not enabled

    def _render_report(self, report, prompt) -> None:
        status = report.request.status.upper()
        self._set_status(
            f"{status} — {report.task.state.value} — {prompt.language}/{prompt.domain}",
            report.request.status,
        )
        self._append_message(
            "agent",
            self.controller.sanitize_output(
                f"اللغة: {prompt.language}\nالنية: {prompt.understood.intent.value}\n"
                f"الثقة: {prompt.understood.confidence:.2f}"
            ),
        )
        execution = report.request.execution
        if execution is None:
            self._append_message(
                "agent",
                self.controller.sanitize_output("لم تبدأ الأدوات: القرار يحتاج توضيحاً أو تأجيلاً."),
            )
            return
        for step in execution.steps:
            evidence = ", ".join(step.evidence) or "none"
            self._append_message(
                "step",
                self.controller.sanitize_output(
                    f"{step.step_id} · {step.status.value}\n{step.summary}\nالدليل: {evidence}"
                ),
            )
        self._append_message(
            "agent", self.controller.sanitize_output(f"النتيجة النهائية: {execution.status.value}")
        )

    def _append_message(self, role: str, text: str) -> None:
        self.history.append((role, text))
        message = Label(
            text=f"[{role}]\n{text}",
            color=(0.08, 0.08, 0.12, 1),
            size_hint_y=None,
            halign="left",
            valign="top",
            padding=(12, 8),
        )
        message.bind(texture_size=lambda instance, size: setattr(instance, "height", size[1] + 18))
        message.bind(
            size=lambda instance, size: setattr(instance, "text_size", (size[0] - 24, None))
        )
        self.transcript.add_widget(message)

    def _set_status(self, text: str, state: str) -> None:
        self.status.text = f"● {text}"
        self.status.color = {
            "succeeded": (0.05, 0.45, 0.16, 1),
            "failed": (0.65, 0.08, 0.08, 1),
            "warning": (0.65, 0.35, 0.02, 1),
            "planning": (0.12, 0.28, 0.65, 1),
            "executing": (0.42, 0.20, 0.65, 1),
        }.get(state, (0.12, 0.12, 0.16, 1))

    def _clear_chat(self, _button) -> None:
        self.transcript.clear_widgets()
        self.history.clear()
        self._set_status("جاهز / Ready", "ready")
        self._append_message("system", STATUS_TEXT)

    def _write_startup_error(self, error: Exception) -> None:
        try:
            app_dir = Path(self.user_data_dir)
            app_dir.mkdir(parents=True, exist_ok=True)
            (app_dir / "startup.log").write_text(format_exc(), encoding="utf-8")
        except Exception:
            Logger.exception("Z: could not write startup.log")


if __name__ == "__main__":
    ZApp().run()
