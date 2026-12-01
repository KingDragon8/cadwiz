"""Truthful activity feedback; no model changes, assistant calls or fake geometry."""
import contextlib
import hashlib
import json
import math
import platform
import time
from pathlib import Path

MODEL_TOOLS = frozenset({'build_model', 'edit_object', 'import_mesh', 'mesh_edit',
                         'swap_part', 'repair_mesh', 'annular_edit', 'document_operation', 'render', 'model_health', 'export'})


def timing_key(tool, arguments):
    from integrations.cadwiz_plugin import CADWIZ_VERSION
    payload = json.dumps([CADWIZ_VERSION, platform.system(), tool, arguments], sort_keys=True, default=str)
    return hashlib.sha256(payload.encode('utf8')).hexdigest()


class TimingHistory:
    """Machine-local timings keyed by opaque request fingerprint, not model text."""
    def __init__(self, path):
        self.path = Path(path)
        self.samples = {}
        self.seen = []
        self.writable = True
        if self.path.exists():
            try:
                if self.path.is_symlink():
                    raise ValueError('Linked timing history')
                if self.path.stat().st_size > 256_000:
                    raise ValueError('Oversized timing history')
                data = json.loads(self.path.read_text(encoding='utf8'))
                if data.get('schema') != 1 or not isinstance(data.get('samples'), dict):
                    raise ValueError('Unrecognized timing history')
                seen = data.get('seen', [])
                if not isinstance(seen, list):
                    raise ValueError('Invalid timing identifiers')
                self.seen = [v for v in seen[-500:] if isinstance(v, str) and len(v) == 64]
                for key, values in list(data['samples'].items())[-200:]:
                    if len(key) == 64 and all(c in '0123456789abcdef' for c in key) and isinstance(values, list):
                        self.samples[key] = [v for v in values[-20:] if type(v) in (int, float)
                                             and math.isfinite(v) and .05 <= v <= 86400]
            except (OSError, ValueError, TypeError, AttributeError):
                self.writable = False  # Preserve unreadable history; never block a build.

    def record(self, key, seconds, operation_id):
        if (not isinstance(key, str) or len(key) != 64 or any(c not in '0123456789abcdef' for c in key)
                or not isinstance(operation_id, str) or len(operation_id) != 64 or operation_id in self.seen
                or type(seconds) not in (int, float) or not math.isfinite(seconds) or not .05 <= seconds <= 86400):
            return
        self.seen = (self.seen + [operation_id])[-500:]
        values = self.samples.pop(key, [])
        self.samples[key] = (values + [seconds])[-20:]
        self.samples = dict(list(self.samples.items())[-200:])
        if self.writable:
            from integrations.cadwiz_plugin.install_setup import atomic_write
            with contextlib.suppress(OSError, ValueError):
                atomic_write(self.path, json.dumps({'schema': 1, 'samples': self.samples, 'seen': self.seen}))

    def estimate(self, key):
        values = self.samples.get(key, [])
        if len(values) < 5 or max(values) > 3 * min(values):
            return None
        return max(1, math.floor(min(values) * .7)), max(2, math.ceil(max(values) * 1.5))


class ProgressState:
    def __init__(self):
        self.waiting_since = None
        self.context = None
        self.seen = None
        self.finished = None

    def request(self, context, now, previous_id=None):
        self.waiting_since, self.context = now, context
        self.finished = None
        self.seen = previous_id

    def sample(self, bridge, context, now):
        active = getattr(bridge, 'active_tool', '')
        if active in MODEL_TOOLS:
            self.waiting_since = None
            self.finished = None
            started = getattr(bridge, 'active_started', now)
            return 'Working in FreeCAD', max(0, int(now - started)), True
        last = getattr(bridge, 'last_operation', None) or {}
        if last.get('id') != self.seen and last.get('tool') in MODEL_TOOLS:
            self.seen = last['id']
            self.waiting_since = None
            if 0 <= now - last.get('finished', 0) <= 10:
                message = ('CADWiz operation finished — check the model and assistant results.'
                           if last.get('ok') else 'CADWiz could not complete this step. Check your assistant for details.')
                self.finished = message, now
        if self.finished:
            message, started = self.finished
            if now - started < 10:
                return message, 0, False
            self.finished = None
        if self.waiting_since is not None:
            if context != self.context:
                self.waiting_since = None
                return None
            elapsed = max(0, int(now - self.waiting_since))
            message = ('Waiting for your assistant to start the 3D build' if elapsed < 45 else
                       'Still waiting for your assistant — return to its chat to continue')
            return message, elapsed, True
        return None


class BuildProgress:
    def __init__(self, panel):
        self.panel = panel
        self.state = ProgressState()
        from integrations.cadwiz_plugin.session import plugin_data_dir
        self.timings = TimingHistory(plugin_data_dir() / 'build-timings.json')
        self.recorded_timing = None
        self.native = None
        self.communication = self.make_label(panel.canvas, 'CADWiz_Communication_Progress')
        panel.content.destroyed.connect(self.close)

    def make_label(self, parent, name):
        W, C = self.panel.QtWidgets, self.panel.QtCore
        label = W.QLabel(parent)
        label.setObjectName(name)
        label.setWordWrap(True)
        label.setAlignment(C.Qt.AlignCenter)
        label.setAttribute(C.Qt.WA_TransparentForMouseEvents, True)
        label.setStyleSheet('QLabel { background: #E8F0FE; color: #0D47A1; border: 2px solid #1565C0; '
                            'border-radius: 10px; padding: 12px; padding-bottom: 32px; font-size: 18px; font-weight: 600; }')
        bar = W.QProgressBar(label)
        bar.setObjectName(name + '_Bar')
        bar.setAttribute(C.Qt.WA_TransparentForMouseEvents, True)
        bar.setTextVisible(False)
        bar.setRange(0, 0)
        bar.setStyleSheet('QProgressBar { border: none; border-radius: 5px; background: #DCE7F7; } '
                         'QProgressBar::chunk { background: #1565C0; border-radius: 5px; }')
        label._cadwiz_bar = bar
        label.hide()
        return label

    def context(self):
        return str(self.panel.screen().folder)

    def request(self):
        previous = getattr(self.panel.bridge(), 'last_operation', None) or {}
        self.state.request(self.context(), time.monotonic(), previous.get('id'))
        self.tick()

    def native_parent(self):
        gui = self.panel.gui()
        if gui is None:
            return None
        mdi = gui.getMainWindow().findChild(self.panel.QtWidgets.QMdiArea)
        return mdi.viewport() if mdi is not None else None

    def tick(self):
        now = time.monotonic()
        bridge = self.panel.bridge()
        last = getattr(bridge, 'last_operation', None) or {}
        if last.get('id') != self.recorded_timing:
            self.recorded_timing = last.get('id')
            if last.get('ok'):
                self.timings.record(last.get('timing_key'), last.get('duration'), last.get('run_id'))
        status = self.state.sample(bridge, self.context(), now)
        estimate = self.timings.estimate(getattr(bridge, 'active_timing_key', ''))
        parent = self.native_parent() if status else None
        if parent is not None and (self.native is None or self.native.parentWidget() is not parent):
            if self.native is not None:
                self.native.deleteLater()
            self.native = self.make_label(parent, 'CADWiz_Native_Progress')
        for label in (self.communication, self.native):
            if label is None:
                continue
            if status is None:
                label.hide()
                continue
            message, elapsed, animated = status
            dots = '.' * (int(now * 3) % 3 + 1) if animated else ''
            timing = f'\n{elapsed} seconds elapsed' if animated else ''
            if animated and getattr(bridge, 'active_tool', '') in MODEL_TOOLS and estimate:
                low, high = estimate
                timing += (f'\nRoughly {max(1, low - elapsed)}–{high - elapsed} seconds remaining' if elapsed < high else
                           '\nTaking longer than similar previous operations')
            label.setText(message + dots + timing)
            parent = label.parentWidget()
            width = max(1, min(440, parent.width() - 24))
            label.setFixedWidth(width)
            label.adjustSize()
            bar = label._cadwiz_bar
            bar.setGeometry(12, label.height() - 22, max(1, width - 24), 12)
            bar.setRange(0, 0 if animated else 1)
            bar.setValue(1 if not animated and 'operation finished' in message else 0)
            label.move(max(0, (parent.width() - width) // 2), max(0, min(24, parent.height() - label.height())))
            label.show()
            label.raise_()

    def close(self, *_args):
        for label in (self.communication, self.native):
            if label is not None:
                with contextlib.suppress(RuntimeError):
                    label.hide()
                    label.deleteLater()
