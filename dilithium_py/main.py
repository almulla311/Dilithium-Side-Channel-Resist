#!/usr/bin/env python3
import matplotlib
matplotlib.use('Qt5Agg')

import os, sys, time, math, psutil, hmac
from PyQt5 import QtWidgets, QtGui, QtCore
from PyQt5.QtWidgets import QHeaderView, QAbstractScrollArea, QSizePolicy
import matplotlib.pyplot as plt
from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg as FigureCanvas

# Your Dilithium wrappers (same API you already use)
from dilithium import Dilithium2, Dilithium3, Dilithium5


# ---------------- Helpers ----------------
def get_memory_usage():
    return psutil.Process(os.getpid()).memory_info().rss / 1024  # KB

def get_cpu_usage():
    return psutil.cpu_percent(interval=None)

def estimate_power_consumption(cpu_usage, duration, base_power=15):
    return (cpu_usage / 100) * base_power * duration

def now_ms() -> float:
    return time.perf_counter() * 1000.0

def percentile(sorted_vals, p: float) -> float:
    if not sorted_vals:
        return 0.0
    idx = (len(sorted_vals) - 1) * p
    lo = math.floor(idx); hi = math.ceil(idx)
    if lo == hi:
        return sorted_vals[int(idx)]
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (idx - lo)

def pad_to_budget_ms(fn, budget_ms: float):
    """
    Run fn(); if it finishes quicker than budget_ms, sleep to pad.
    Returns (observed_ms, result) with observed_ms ≈ budget_ms for fast runs.
    """
    t0 = now_ms()
    result = fn()
    elapsed = now_ms() - t0
    remain = budget_ms - elapsed
    if remain > 0:
        time.sleep(remain / 1000.0)
        elapsed = budget_ms
    return elapsed, result


# ---------------- Side-channel noise (lightweight demo) ----------------
SC_NOISE_ITERS = 16

def apply_light_sc_noise():
    a = b"\x00" * 32
    b2 = b"\x00" * 32

    for _ in range(2):
        _ = hmac.compare_digest(a, b2)

    acc = 0
    for i in range(SC_NOISE_ITERS):
        acc ^= a[i & 31]
    return acc


# ---------------- LIGHT UI Theme ----------------
THEME = {
    "bg_1": "#f7f9fc",
    "bg_2": "#eef2f7",

    "panel": "#ffffff",
    "panel_2": "#f6f8fc",

    "border": "#d7dee9",
    "border_soft": "#e6ebf3",

    "text": "#0f172a",
    "muted": "#475569",

    "accent_blue": "#2563eb",
    "accent_pink": "#db2777",
    "accent_green": "#059669",
    "accent_amber": "#d97706",
    "accent_purple": "#7c3aed",
}

def make_app_stylesheet():
    t = THEME
    return f"""
/* ---------- Window background ---------- */
QMainWindow#MainWindow {{
    background-color: qlineargradient(
        x1:0, y1:0, x2:1, y2:1,
        stop:0 {t['bg_1']}, stop:1 {t['bg_2']}
    );
}}
QWidget {{
    color: {t['text']};
    font-family: "Arial";
}}

/* ---------- Cards ---------- */
QFrame#Card {{
    background-color: {t['panel']};
    border: 1px solid {t['border']};
    border-radius: 14px;
}}
QFrame#SoftCard {{
    background-color: {t['panel_2']};
    border: 1px solid {t['border_soft']};
    border-radius: 12px;
}}

/* ---------- Titles ---------- */
QLabel#CardTitle {{
    color: {t['muted']};
    font-size: 12px;
    font-weight: bold;
    letter-spacing: 0.4px;
}}

/* ---------- Side Labels (RIGHT of tables) ---------- */
QLabel#SectionLabelBlueSide {{
    background-color: rgba(37, 99, 235, 0.08);
    color: {t['accent_blue']};
    border: 1px solid rgba(37, 99, 235, 0.25);
    padding: 10px 10px;
    border-radius: 12px;
    font-size: 12px;
    font-weight: bold;
}}
QLabel#SectionLabelPinkSide {{
    background-color: rgba(219, 39, 119, 0.08);
    color: {t['accent_pink']};
    border: 1px solid rgba(219, 39, 119, 0.25);
    padding: 10px 10px;
    border-radius: 12px;
    font-size: 12px;
    font-weight: bold;
}}

/* ---------- Text input ---------- */
QTextEdit {{
    background-color: {t['panel_2']};
    color: {t['text']};
    border: 1px solid {t['border']};
    border-radius: 12px;
    padding: 10px;
    font-size: 15px;
}}
QTextEdit:focus {{
    border: 1px solid {t['accent_blue']};
    background-color: #ffffff;
}}

/* ---------- ComboBox ---------- */
QComboBox {{
    background-color: {t['panel_2']};
    color: {t['text']};
    border: 1px solid {t['border']};
    border-radius: 10px;
    padding: 6px 10px;
    font-size: 13px;
    font-weight: bold;
}}
QComboBox::drop-down {{
    border: 0px;
}}
QComboBox QAbstractItemView {{
    background-color: {t['panel']};
    selection-background-color: rgba(37, 99, 235, 0.10);
}}

/* ---------- Buttons ---------- */
QPushButton {{
    border-radius: 12px;
    padding: 10px 14px;
    font-size: 13px;
    font-weight: bold;
    border: 1px solid {t['border']};
}}
QPushButton#btnBaseline {{
    background-color: rgba(37, 99, 235, 0.10);
    color: {t['accent_blue']};
}}
QPushButton#btnTiming {{
    background-color: rgba(124, 58, 237, 0.10);
    color: {t['accent_purple']};
}}
QPushButton#btnFault {{
    background-color: rgba(5, 150, 105, 0.10);
    color: {t['accent_green']};
}}
QPushButton:hover {{
    border: 1px solid rgba(15, 23, 42, 0.20);
}}
QPushButton:pressed {{
    background-color: rgba(15, 23, 42, 0.04);
}}

/* ---------- Tables ---------- */
QTableView {{
    background-color: {t['panel_2']};
    color: {t['text']};
    border: 1px solid {t['border_soft']};
    border-radius: 10px;
    gridline-color: rgba(71, 85, 105, 0.15);
    selection-background-color: rgba(37, 99, 235, 0.08);
    selection-color: {t['text']};
    font-size: 12px;
}}
QHeaderView::section {{
    background-color: rgba(15, 23, 42, 0.03);
    color: {t['muted']};
    border: 0px;
    padding: 6px 8px;
    font-weight: bold;
}}
QTableCornerButton::section {{
    background-color: rgba(15, 23, 42, 0.03);
    border: 0px;
}}

/* ---------- Scrollbars base ---------- */
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
    margin: 2px 2px 2px 2px;
    border-radius: 5px;
}}
QScrollBar::handle:vertical {{
    background: rgba(71, 85, 105, 0.20);
    min-height: 28px;
    border-radius: 5px;
}}
QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {{
    height: 0px;
}}
QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {{
    background: transparent;
}}

/* ---------- Summary table: match BLUE side label ---------- */
QTableView#SummaryTable QHeaderView::section {{
    color: {t['accent_blue']};
    background-color: rgba(37, 99, 235, 0.06);
}}
QTableView#SummaryTable QScrollBar::handle:vertical {{
    background: rgba(37, 99, 235, 0.45);
}}

/* ---------- Details table: match PINK side label ---------- */
QTableView#DetailsTable QHeaderView::section {{
    color: {t['accent_pink']};
    background-color: rgba(219, 39, 119, 0.06);
}}
QTableView#DetailsTable QScrollBar::handle:vertical {{
    background: rgba(219, 39, 119, 0.45);
}}
"""


# ---------------- UI ----------------
class MyApp(QtWidgets.QMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent)
        QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
        QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps, True)
        self.selected_enc = "dilithium2"
        self._build_ui()

    def _build_ui(self):
        self.resize(1440, 960)
        self.setMinimumSize(980, 600)

        self.setObjectName("MainWindow")
        self.setStyleSheet(make_app_stylesheet())

        central = QtWidgets.QWidget(self)
        central.setObjectName("central")
        self.setCentralWidget(central)

        master = QtWidgets.QVBoxLayout(central)
        master.setContentsMargins(14, 14, 14, 14)
        master.setSpacing(14)

        # =========================
        # Main vertical splitter
        # =========================
        mainSplit = QtWidgets.QSplitter(QtCore.Qt.Vertical)
        mainSplit.setChildrenCollapsible(False)

        # =========================
        # TOP AREA (Controls left, Input right)
        # =========================
        topContainer = QtWidgets.QWidget()
        topLayout = QtWidgets.QHBoxLayout(topContainer)
        topLayout.setContentsMargins(0, 0, 0, 0)

        topSplit = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        topSplit.setChildrenCollapsible(False)

        # --- Control Center card (LEFT)
        controlCard = QtWidgets.QFrame()
        controlCard.setObjectName("Card")
        controlVBox = QtWidgets.QVBoxLayout(controlCard)
        controlVBox.setContentsMargins(14, 14, 14, 14)
        controlVBox.setSpacing(10)

        lblCtrl = QtWidgets.QLabel("CONTROL CENTER")
        lblCtrl.setObjectName("CardTitle")
        controlVBox.addWidget(lblCtrl)

        self.comboBox = QtWidgets.QComboBox()
        self.comboBox.addItems(["dilithium2", "dilithium3", "dilithium5"])
        self.comboBox.setCurrentIndex(0)
        self.comboBox.setMinimumHeight(36)
        controlVBox.addWidget(self.comboBox)

        btnFont = QtGui.QFont("Arial")
        btnFont.setBold(True)
        btnFont.setPointSize(11)

        self.btnBaseline = QtWidgets.QPushButton("Sign + Verify")
        self.btnBaseline.setFont(btnFont)
        self.btnBaseline.setObjectName("btnBaseline")
        self.btnBaseline.setMinimumHeight(42)

        self.btnTiming = QtWidgets.QPushButton("Timing Hardening")
        self.btnTiming.setFont(btnFont)
        self.btnTiming.setObjectName("btnTiming")
        self.btnTiming.setMinimumHeight(42)

        self.btnFault = QtWidgets.QPushButton("Fault Awareness")
        self.btnFault.setFont(btnFont)
        self.btnFault.setObjectName("btnFault")
        self.btnFault.setMinimumHeight(42)

        controlVBox.addWidget(self.btnBaseline)
        controlVBox.addWidget(self.btnTiming)
        controlVBox.addWidget(self.btnFault)
        controlVBox.addStretch(1)

        # --- Input card (RIGHT)
        inputCard = QtWidgets.QFrame()
        inputCard.setObjectName("Card")
        inputVBox = QtWidgets.QVBoxLayout(inputCard)
        inputVBox.setContentsMargins(14, 14, 14, 14)
        inputVBox.setSpacing(10)

        lblMsg = QtWidgets.QLabel("MESSAGE INPUT")
        lblMsg.setObjectName("CardTitle")
        inputVBox.addWidget(lblMsg)

        self.textEdit = QtWidgets.QTextEdit()
        self.textEdit.setPlaceholderText("Type your message here ...")
        self.textEdit.setMinimumHeight(140)
        self.textEdit.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        inputVBox.addWidget(self.textEdit)

        topSplit.addWidget(controlCard)
        topSplit.addWidget(inputCard)
        topSplit.setStretchFactor(0, 1)
        topSplit.setStretchFactor(1, 3)

        topLayout.addWidget(topSplit)

        # =========================
        # BOTTOM AREA (Chart left, Data right)
        # =========================
        bottomContainer = QtWidgets.QWidget()
        bottomLayout = QtWidgets.QHBoxLayout(bottomContainer)
        bottomLayout.setContentsMargins(0, 0, 0, 0)

        bottomSplit = QtWidgets.QSplitter(QtCore.Qt.Horizontal)
        bottomSplit.setChildrenCollapsible(False)

        # --- Chart card (LEFT)
        chartCard = QtWidgets.QFrame()
        chartCard.setObjectName("Card")
        chartVBox = QtWidgets.QVBoxLayout(chartCard)
        chartVBox.setContentsMargins(14, 14, 14, 14)
        chartVBox.setSpacing(10)

        lblChart = QtWidgets.QLabel("PERFORMANCE OVERVIEW")
        lblChart.setObjectName("CardTitle")
        chartVBox.addWidget(lblChart)

        self.figure, self.ax = plt.subplots()
        self.canvas = FigureCanvas(self.figure)
        self.canvas.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        chartVBox.addWidget(self.canvas, stretch=1)

        self._style_chart_base()

        # --- Data card (RIGHT)
        dataCard = QtWidgets.QFrame()
        dataCard.setObjectName("Card")
        dataVBox = QtWidgets.QVBoxLayout(dataCard)
        dataVBox.setContentsMargins(14, 14, 14, 14)
        dataVBox.setSpacing(12)

        lblData = QtWidgets.QLabel("DATA PANELS")
        lblData.setObjectName("CardTitle")
        dataVBox.addWidget(lblData)

        # Tables
        self.viewtable = QtWidgets.QTableView()
        self.encryptiontable = QtWidgets.QTableView()

        self.viewtable.setObjectName("SummaryTable")
        self.encryptiontable.setObjectName("DetailsTable")

        for tv in (self.viewtable, self.encryptiontable):
            tv.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
            tv.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarAlwaysOff)
            tv.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarAsNeeded)
            tv.setWordWrap(True)
            tv.setTextElideMode(QtCore.Qt.ElideRight)
            tv.verticalHeader().setVisible(False)

        # Side labels (RIGHT of each table)
        self.lblSummarySide = QtWidgets.QLabel("Summary\nMetrics")
        self.lblSummarySide.setObjectName("SectionLabelBlueSide")
        self.lblSummarySide.setAlignment(QtCore.Qt.AlignCenter)
        self.lblSummarySide.setMinimumWidth(110)
        self.lblSummarySide.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)

        self.lblDetailsSide = QtWidgets.QLabel("Keys &\nResources")
        self.lblDetailsSide.setObjectName("SectionLabelPinkSide")
        self.lblDetailsSide.setAlignment(QtCore.Qt.AlignCenter)
        self.lblDetailsSide.setMinimumWidth(110)
        self.lblDetailsSide.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Expanding)

        # Summary section row
        summarySection = QtWidgets.QFrame()
        summarySection.setObjectName("SoftCard")
        summaryLayout = QtWidgets.QHBoxLayout(summarySection)
        summaryLayout.setContentsMargins(10, 10, 10, 10)
        summaryLayout.setSpacing(10)
        summaryLayout.addWidget(self.viewtable, stretch=1)
        summaryLayout.addWidget(self.lblSummarySide)

        # Details section row
        detailsSection = QtWidgets.QFrame()
        detailsSection.setObjectName("SoftCard")
        detailsLayout = QtWidgets.QHBoxLayout(detailsSection)
        detailsLayout.setContentsMargins(10, 10, 10, 10)
        detailsLayout.setSpacing(10)
        detailsLayout.addWidget(self.encryptiontable, stretch=1)
        detailsLayout.addWidget(self.lblDetailsSide)

        dataVBox.addWidget(summarySection, stretch=1)
        dataVBox.addWidget(detailsSection, stretch=2)

        bottomSplit.addWidget(chartCard)
        bottomSplit.addWidget(dataCard)
        bottomSplit.setStretchFactor(0, 2)
        bottomSplit.setStretchFactor(1, 2)

        bottomLayout.addWidget(bottomSplit)

        # Add containers to main vertical splitter
        mainSplit.addWidget(topContainer)
        mainSplit.addWidget(bottomContainer)
        mainSplit.setStretchFactor(0, 0)
        mainSplit.setStretchFactor(1, 1)

        master.addWidget(mainSplit, stretch=1)

        self.setWindowTitle("Lattice-Based Algorithm")

        # Signals
        self.comboBox.currentIndexChanged.connect(self.handle_enc)
        self.btnBaseline.clicked.connect(lambda: self.process_encryption(mode="baseline"))
        self.btnTiming.clicked.connect(lambda: self.process_encryption(mode="timing"))
        self.btnFault.clicked.connect(lambda: self.process_encryption(mode="fault"))

    def _style_chart_base(self):
        self.figure.patch.set_facecolor(THEME["panel"])
        self.ax.set_facecolor(THEME["panel_2"])
        self.ax.tick_params(colors=THEME["muted"])
        for spine in self.ax.spines.values():
            spine.set_color(THEME["border"])

    def handle_enc(self):
        self.selected_enc = self.comboBox.currentText()

    # ---------------- Core flow ----------------
    def process_encryption(self, mode="baseline"):
        text = self.textEdit.toPlainText().strip()
        if not text:
            QtWidgets.QMessageBox.warning(
                self, "Input Error",
                "The text area is empty. Please enter a message before encrypting."
            )
            return
        message = text.encode("utf-8")

        Scheme = {"dilithium2": Dilithium2, "dilithium3": Dilithium3, "dilithium5": Dilithium5}[self.selected_enc]

        # KeyGen
        cpu_before = get_cpu_usage(); start_mem_keygen = get_memory_usage()
        t0 = time.time(); public_key, private_key = Scheme.keygen(); keygen_time_s = time.time() - t0
        keygen_time = keygen_time_s * 1000.0
        stop_mem_keygen = get_memory_usage(); cpu_after = get_cpu_usage()
        mem_keygen = stop_mem_keygen - start_mem_keygen or '< 1.00'
        cpu_usage = abs((cpu_after - cpu_before) * 1000)
        power_keygen = estimate_power_consumption(cpu_usage, keygen_time_s)

        # Fault-aware helpers
        expected_sig_len = {"dilithium2": 2420, "dilithium3": 3293, "dilithium5": 4595}.get(self.selected_enc, None)

        def core_sign_faultaware():
            sig1 = Scheme.sign(private_key, message)
            ok1 = Scheme.verify(public_key, message, sig1)
            length_fault = (expected_sig_len is not None and len(sig1) != expected_sig_len)
            if (not ok1) or length_fault:
                sig2 = Scheme.sign(private_key, message)
                ok2 = Scheme.verify(public_key, message, sig2)
                if expected_sig_len is not None and len(sig2) != expected_sig_len:
                    ok2 = False
                if not ok2:
                    raise RuntimeError("Fault detected during signing (both attempts invalid).")
                return sig2
            return sig1

        def core_verify_faultaware(signature_bytes):
            sig_a = bytes(signature_bytes)
            sig_b = bytes(signature_bytes)
            ok1 = Scheme.verify(public_key, message, sig_a)
            ok2 = Scheme.verify(public_key, message, sig_b)
            _ = hmac.compare_digest(b"\x01" if ok1 else b"\x00", b"\x01" if ok2 else b"\x00")
            if ok1 != ok2:
                return False
            return (ok1 and ok2)

        # Timing budgets
        sign_budget = verify_budget = None
        if mode == "timing":
            WARMUP, PCTL, EPS_MS = 10, 0.99, 0.25
            sw, vw = [], []
            for _ in range(WARMUP):
                t0 = now_ms(); sig_tmp = Scheme.sign(private_key, message); sw.append(now_ms()-t0)
                t0 = now_ms(); _ = Scheme.verify(public_key, message, sig_tmp); vw.append(now_ms()-t0)
            sign_budget  = percentile(sorted(sw), PCTL) + EPS_MS
            verify_budget = percentile(sorted(vw), PCTL) + EPS_MS

        # Sign
        cpu_before = get_cpu_usage(); start_mem_sign = get_memory_usage()
        if mode == "baseline":
            t0 = time.time(); signature = Scheme.sign(private_key, message); sign_time = (time.time()-t0)*1000.0
        elif mode == "timing":
            t0 = now_ms()
            signature = Scheme.sign(private_key, message)
            sign_time = now_ms() - t0
            apply_light_sc_noise()
        else:
            try:
                t0 = time.time(); signature = core_sign_faultaware(); sign_time = (time.time()-t0)*1000.0
            except RuntimeError as e:
                QtWidgets.QMessageBox.critical(self, "Fault detected", str(e))
                return
        stop_mem_sign = get_memory_usage(); cpu_after = get_cpu_usage()
        mem_sign = stop_mem_sign - start_mem_sign or '< 1.00'
        cpu_usage = abs((cpu_after - cpu_before) * 1000)
        power_sign = estimate_power_consumption(cpu_usage, sign_time/1000.0)
        pu_size, pr_size, sign_size = len(public_key), len(private_key), len(signature)

        # Verify
        cpu_before = get_cpu_usage(); start_mem_verify = get_memory_usage()
        if mode == "baseline":
            t0 = time.time(); valid = Scheme.verify(public_key, message, signature); verify_time = (time.time()-t0)*1000.0
        elif mode == "timing":
            t0 = now_ms()
            valid = Scheme.verify(public_key, message, signature)
            verify_time = now_ms() - t0
            apply_light_sc_noise()
        else:
            t0 = time.time(); valid = core_verify_faultaware(signature); verify_time = (time.time()-t0)*1000.0
        stop_mem_verify = get_memory_usage(); cpu_after = get_cpu_usage()
        mem_verify = stop_mem_verify - start_mem_verify or '< 1.00'
        cpu_usage = abs((cpu_after - cpu_before) * 1000)
        power_verify = estimate_power_consumption(cpu_usage, verify_time/1000.0)
        message_size = len(message)

        # Chart (light theme)
        self.ax.clear()
        self._style_chart_base()

        bars = ["Sign Time", "Verify Time", "KeyGen Time"]
        vals = [sign_time, verify_time, keygen_time]

        bar_colors  = [THEME["accent_blue"], THEME["accent_green"], THEME["accent_amber"]]
        bar_hatches = ["///", "xx", "\\\\"]  # “different shapes” feel
        bar_widths  = [0.55, 0.50, 0.45]

        x = range(len(bars))
        rects = self.ax.bar(
            x, vals,
            color=bar_colors,
            width=bar_widths,
            edgecolor=THEME["text"],
            linewidth=0.8
        )
        for r, h in zip(rects, bar_hatches):
            r.set_hatch(h)

        self.ax.set_xticks(list(x))
        self.ax.set_xticklabels(bars, color=THEME["muted"])
        self.ax.set_title(
            "Performance of Dilithium with Side Channel Resist",
            color=THEME["text"],
            pad=10
        )

        for i, v in enumerate(vals):
            self.ax.text(
                i, v + (max(vals) * 0.03 + 0.05),
                f"{v:.2f} mS",
                ha='center',
                fontsize=10,
                color=THEME["text"]
            )

        self.ax.grid(axis="y", alpha=0.20)
        self.canvas.draw()

        # Summary table
        model = QtGui.QStandardItemModel()
        model.setHorizontalHeaderLabels(["Metric", "Value"])
        mode_label = {"baseline": "Baseline", "timing": "Timing Hardened", "fault": "Fault-Aware"}[mode]
        model.appendRow([QtGui.QStandardItem("Mode"), QtGui.QStandardItem(mode_label)])
        model.appendRow([QtGui.QStandardItem("KeyGen Time"), QtGui.QStandardItem(f"{keygen_time:.6f} mS")])
        model.appendRow([QtGui.QStandardItem("Sign Time"), QtGui.QStandardItem(f"{sign_time:.6f} mS")])
        model.appendRow([QtGui.QStandardItem("Verify Time"), QtGui.QStandardItem(f"{verify_time:.6f} mS")])
        model.appendRow([QtGui.QStandardItem("Message Size"), QtGui.QStandardItem(f"{message_size} bytes")])
        model.appendRow([QtGui.QStandardItem("Signature Validation"), QtGui.QStandardItem("Valid" if valid else "Invalid")])
        self.viewtable.setModel(model)

        header = self.viewtable.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        self.viewtable.setSizeAdjustPolicy(QAbstractScrollArea.AdjustIgnored)
        self.viewtable.horizontalHeader().setStretchLastSection(True)

        # Details table
        view_model = QtGui.QStandardItemModel()
        view_model.setHorizontalHeaderLabels(["Key Type", "Key Value"])
        view_model.appendRow([QtGui.QStandardItem("Public Key"), QtGui.QStandardItem(str(public_key))])
        view_model.appendRow([QtGui.QStandardItem("Private Key"), QtGui.QStandardItem(str(private_key))])
        view_model.appendRow([QtGui.QStandardItem("Signature"), QtGui.QStandardItem(str(signature))])
        view_model.appendRow([QtGui.QStandardItem("Estimated Power\nUsed for KeyGen"), QtGui.QStandardItem(f"{power_keygen:.4f} mJoules")])
        view_model.appendRow([QtGui.QStandardItem("Estimated Power\nUsed for Signing"), QtGui.QStandardItem(f"{power_sign:.4f} mJoules")])
        view_model.appendRow([QtGui.QStandardItem("Estimated Power\nUsed for Verification"), QtGui.QStandardItem(f"{power_verify:.4f} mJoules")])
        view_model.appendRow([QtGui.QStandardItem("Peak Memory Usage\nfor Key Generation"), QtGui.QStandardItem(f"{mem_keygen} KB")])
        view_model.appendRow([QtGui.QStandardItem("Peak Memory Usage\nfor Signature"), QtGui.QStandardItem(f"{mem_sign} KB")])
        view_model.appendRow([QtGui.QStandardItem("Peak Memory Usage\nfor Verification"), QtGui.QStandardItem(f"{mem_verify} KB")])
        view_model.appendRow([QtGui.QStandardItem("Public Key Size"), QtGui.QStandardItem(f"{pu_size} byte")])
        view_model.appendRow([QtGui.QStandardItem("Private Key Size"), QtGui.QStandardItem(f"{pr_size} byte")])
        view_model.appendRow([QtGui.QStandardItem("Signature Size"), QtGui.QStandardItem(f"{sign_size} byte")])
        self.encryptiontable.setModel(view_model)

        header2 = self.encryptiontable.horizontalHeader()
        header2.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header2.setSectionResizeMode(1, QHeaderView.Stretch)
        self.encryptiontable.setSizeAdjustPolicy(QAbstractScrollArea.AdjustIgnored)
        self.encryptiontable.horizontalHeader().setStretchLastSection(True)


def main():
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
    QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_UseHighDpiPixmaps, True)
    app = QtWidgets.QApplication(sys.argv)
    win = MyApp()
    win.show()
    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
