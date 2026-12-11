"""Native UI smoke test; never saves mappings or sends to VRChat."""
from pathlib import Path
import sys
from unittest.mock import patch
from PIL import ImageGrab
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from gatofocus.ui import App

app = App(ROOT)
app.attributes('-topmost', True)
failures = []


def check():
    try:
        app.reaction_settings()
        app.update()
        editor = app.reaction_editor
        editor.attributes('-topmost', True)
        editor.lift()
        assert editor.winfo_exists()
        if editor.catalog:
            avatar = editor.labels[editor.avatar.get()]
            if avatar['parameters']:
                key,var,box,on,off = editor.rows[0]
                var.set(next(iter(avatar['parameters'])))
                on.set('invalid')
                editor.save()
                assert editor.message.cget('text')
                on.set('1'); off.set('0')
                with patch.object(app.engine,'update') as save:
                    editor.save()
                    assert save.call_count == 1
                    assert save.call_args.kwargs['reactions'] is True
                    assert len(save.call_args.kwargs['reaction_maps'][avatar['id']]) == 1
        app.update()
        editor.update()
        time.sleep(.3)
        ImageGrab.grab(bbox=(editor.winfo_rootx(),editor.winfo_rooty(),editor.winfo_rootx()+editor.winfo_width(),editor.winfo_rooty()+editor.winfo_height())).save(ROOT/'.work/reactions-ui.png')
        editor.event_generate('<Escape>')
        app.update()
        if editor.winfo_exists():
            editor.destroy()
        app.geometry('800x810')
        app.lift()
        app.update()
        time.sleep(.3)
        ImageGrab.grab(bbox=(app.winfo_rootx(),app.winfo_rooty(),app.winfo_rootx()+app.winfo_width(),app.winfo_rooty()+app.winfo_height())).save(ROOT/'.work/main-ui-02.png')
        app.engine.set_enabled(True)
        app.after(1500,finish)
    except Exception as exc:
        failures.append(repr(exc))
        finish()


def finish():
    try:
        assert all(t.is_alive() for t in app.engine.threads)
        app.engine.set_enabled(False)
    except Exception as exc:
        failures.append(repr(exc))
    finally:
        app.close()


app.after(700,check)
app.mainloop()
if failures:
    raise SystemExit('; '.join(failures))
print('Native UI, mapping validation, mocked save, resize and worker lifecycle: PASS')
