"""AGENT Z Android entry point. The agent engine is intentionally not present yet."""

from kivy.app import App
from kivy.core.window import Window
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.label import Label
from kivy.uix.textinput import TextInput


APP_TITLE = "Z"
STATUS_TEXT = "واجهة أولية فقط — لم يُنفّذ محرك الوكيل بعد"


class ZApp(App):
    """Minimal Python-only UI shell; it does not claim or simulate agent work."""

    title = APP_TITLE

    def build(self):
        Window.clearcolor = (0.96, 0.97, 0.99, 1)
        root = BoxLayout(orientation="vertical", padding=24, spacing=16)
        root.add_widget(Label(text=APP_TITLE, font_size="30sp", size_hint_y=None, height=64))
        root.add_widget(Label(text=STATUS_TEXT, font_size="16sp", halign="center"))
        root.add_widget(
            TextInput(
                hint_text="سيُتاح الإدخال عندما تُنفّذ واجهة المحادثة",
                multiline=False,
                disabled=True,
                size_hint_y=None,
                height=52,
            )
        )
        return root


if __name__ == "__main__":
    ZApp().run()
