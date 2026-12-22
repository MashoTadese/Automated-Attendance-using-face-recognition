"""
ui/evaluation_frame.py
----------------------
System evaluation page — measures and records:
  - Processing speed (FPS)
  - Recognition accuracy
  - False Acceptance Rate (FAR)
  - False Rejection Rate (FRR)

Presents results in a table and exports to CSV/PDF for the
academic report.
"""

import threading
import time
import cv2
import numpy as np
import customtkinter as ctk
from tkinter import messagebox
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from datetime import datetime
from PIL import Image, ImageTk

from config.settings import (
    COLOR_PRIMARY, COLOR_SUCCESS, COLOR_DANGER, COLOR_CARD_BG,
    FONT_FAMILY, FONT_SIZE_H1, FONT_SIZE_H3, FONT_SIZE_BODY, FONT_SIZE_SMALL,
    CAMERA_INDEX, CAMERA_WIDTH, CAMERA_HEIGHT, EXPORTS_DIR,
)
from face_recognition_module.pipeline_manager import pipeline_manager
from services.student_service import StudentService
from database.models import User

import os, csv


class EvaluationFrame(ctk.CTkFrame):

    def __init__(self, parent, current_user: User, **kwargs):
        super().__init__(parent, fg_color="transparent", **kwargs)
        self.current_user = current_user
        self.student_svc  = StudentService()

        # Test session state
        self._cap           = None
        self._running       = False
        self._stop_event    = threading.Event()
        self._photo         = None
        self._test_log: list = []   # list of result dicts

        # Live metrics
        self._fps_history: list   = []
        self._frame_times: list   = []
        self._correct    = 0
        self._incorrect  = 0
        self._missed     = 0

        # For manual test entry
        self._expected_student_id: int = None

        self._chart_canvas = None
        self._build()

    def on_enter(self):
        pipeline_manager.start_loading(self._on_model_ready)
        if pipeline_manager.ready:
            self._on_model_ready(True, "Model ready.")

    def on_leave(self):
        self._stop_test()

    # ── Layout ─────────────────────────────────────────────────────────────

    def _build(self):
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # ── Header ──────────────────────────────────────────────────────
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        ctk.CTkLabel(
            hdr, text="System Evaluation",
            font=(FONT_FAMILY, FONT_SIZE_H1, "bold"), text_color="#202124",
        ).pack(side="left")
        ctk.CTkLabel(
            hdr,
            text="Measures FPS, accuracy, false acceptance rate, and false rejection rate.",
            font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#5f6368",
        ).pack(side="left", padx=12)

        # ── Metric cards ────────────────────────────────────────────────
        cards = ctk.CTkFrame(self, fg_color="transparent")
        cards.grid(row=1, column=0, sticky="ew", pady=(0, 12))
        for i in range(5):
            cards.grid_columnconfigure(i, weight=1)

        metrics = [
            ("fps",      "Avg FPS",         "⚡", "#1a73e8"),
            ("accuracy", "Accuracy",         "✅", "#34a853"),
            ("far",      "False Accept",     "⚠️",  "#fbbc04"),
            ("frr",      "False Reject",     "❌", "#ea4335"),
            ("total",    "Total Tests",      "🔢", "#5f6368"),
        ]
        self._metric_labels = {}
        for col, (key, label, icon, color) in enumerate(metrics):
            card = ctk.CTkFrame(cards, fg_color=COLOR_CARD_BG, corner_radius=12)
            card.grid(row=0, column=col, padx=6, sticky="ew")
            inner = ctk.CTkFrame(card, fg_color="transparent")
            inner.pack(expand=True, padx=12, pady=10)
            ctk.CTkLabel(inner, text=icon,
                         font=(FONT_FAMILY, 24)).pack()
            val = ctk.CTkLabel(
                inner, text="—",
                font=(FONT_FAMILY, 22, "bold"), text_color=color,
            )
            val.pack()
            ctk.CTkLabel(
                inner, text=label,
                font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#5f6368",
            ).pack()
            self._metric_labels[key] = val

        # ── Main area: camera + controls + log ──────────────────────────
        main = ctk.CTkFrame(self, fg_color="transparent")
        main.grid(row=2, column=0, sticky="nsew")
        main.grid_columnconfigure(0, weight=2)
        main.grid_columnconfigure(1, weight=1)
        main.grid_columnconfigure(2, weight=2)
        main.grid_rowconfigure(0, weight=1)

        # Camera
        cam_card = ctk.CTkFrame(main, fg_color=COLOR_CARD_BG, corner_radius=12)
        cam_card.grid(row=0, column=0, padx=(0, 6), sticky="nsew")
        cam_card.grid_rowconfigure(1, weight=1)
        cam_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(cam_card, text="Camera",
                     font=(FONT_FAMILY, FONT_SIZE_H3, "bold")
                     ).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 4))
        self._cam_label = ctk.CTkLabel(
            cam_card, text="Press Start Test",
            fg_color="#1a1a1a", corner_radius=8,
            font=(FONT_FAMILY, FONT_SIZE_BODY), text_color="#9aa0a6",
        )
        self._cam_label.grid(row=1, column=0, padx=12, pady=(0, 8), sticky="nsew")

        # Controls panel
        ctrl = ctk.CTkFrame(main, fg_color=COLOR_CARD_BG, corner_radius=12)
        ctrl.grid(row=0, column=1, padx=6, sticky="nsew")
        ctrl.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(ctrl, text="Test Controls",
                     font=(FONT_FAMILY, FONT_SIZE_H3, "bold")
                     ).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 8))

        # Expected student selector
        ctk.CTkLabel(ctrl, text="Expected Student\n(who is in front of camera):",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#5f6368",
                     anchor="w").grid(row=1, column=0, sticky="w", padx=16)
        self._expected_var = ctk.StringVar(value="(select)")
        self._student_menu = ctk.CTkOptionMenu(
            ctrl, variable=self._expected_var, values=["(loading…)"],
            height=34, font=(FONT_FAMILY, FONT_SIZE_SMALL),
            command=self._on_student_select,
        )
        self._student_menu.grid(row=2, column=0, padx=16, pady=(2, 12), sticky="ew")

        # Scenario selector
        ctk.CTkLabel(ctrl, text="Test Scenario:",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#5f6368",
                     anchor="w").grid(row=3, column=0, sticky="w", padx=16)
        self._scenario_var = ctk.StringVar(value="Correct recognition")
        ctk.CTkOptionMenu(
            ctrl, variable=self._scenario_var,
            values=[
                "Correct recognition",
                "False acceptance test",
                "False rejection test",
                "Lighting variation",
                "Distance variation",
                "Head pose variation",
            ],
            height=34, font=(FONT_FAMILY, FONT_SIZE_SMALL),
        ).grid(row=4, column=0, padx=16, pady=(2, 12), sticky="ew")

        # Lighting note
        ctk.CTkLabel(ctrl, text="Lighting condition:",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#5f6368",
                     anchor="w").grid(row=5, column=0, sticky="w", padx=16)
        self._lighting_var = ctk.StringVar(value="Normal")
        ctk.CTkOptionMenu(
            ctrl, variable=self._lighting_var,
            values=["Normal", "Bright", "Dim", "Backlit"],
            height=34, font=(FONT_FAMILY, FONT_SIZE_SMALL),
        ).grid(row=6, column=0, padx=16, pady=(2, 12), sticky="ew")

        # Start/stop buttons
        self._start_btn = ctk.CTkButton(
            ctrl, text="▶  Start Test", height=38,
            fg_color=COLOR_SUCCESS, hover_color="#2d8a4e",
            font=(FONT_FAMILY, FONT_SIZE_BODY, "bold"),
            command=self._start_test,
        )
        self._start_btn.grid(row=7, column=0, padx=16, pady=(0, 6), sticky="ew")

        self._stop_btn = ctk.CTkButton(
            ctrl, text="■  Stop", height=38, state="disabled",
            fg_color=COLOR_DANGER, hover_color="#c5392e",
            font=(FONT_FAMILY, FONT_SIZE_BODY),
            command=self._stop_test,
        )
        self._stop_btn.grid(row=8, column=0, padx=16, pady=(0, 12), sticky="ew")

        # Log a manual result
        ctk.CTkFrame(ctrl, height=1, fg_color="#e0e0e0"
                     ).grid(row=9, column=0, sticky="ew", padx=16, pady=4)
        ctk.CTkLabel(ctrl, text="Log one test result manually:",
                     font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#5f6368"
                     ).grid(row=10, column=0, sticky="w", padx=16, pady=(4, 2))

        manual_btns = ctk.CTkFrame(ctrl, fg_color="transparent")
        manual_btns.grid(row=11, column=0, padx=16, pady=(0, 8), sticky="ew")
        manual_btns.grid_columnconfigure((0, 1, 2), weight=1)

        ctk.CTkButton(
            manual_btns, text="✅ Correct", height=32,
            fg_color="#34a853", hover_color="#2d8a4e",
            font=(FONT_FAMILY, 10, "bold"),
            command=lambda: self._log_result("correct"),
        ).grid(row=0, column=0, padx=2)
        ctk.CTkButton(
            manual_btns, text="❌ FA", height=32,
            fg_color="#fbbc04", hover_color="#f9a825",
            text_color="#202124",
            font=(FONT_FAMILY, 10, "bold"),
            command=lambda: self._log_result("false_accept"),
        ).grid(row=0, column=1, padx=2)
        ctk.CTkButton(
            manual_btns, text="⚠️ FR", height=32,
            fg_color="#ea4335", hover_color="#c5392e",
            font=(FONT_FAMILY, 10, "bold"),
            command=lambda: self._log_result("false_reject"),
        ).grid(row=0, column=2, padx=2)

        # Export + Clear
        ctk.CTkButton(
            ctrl, text="📊  Export Results", height=34,
            fg_color=COLOR_PRIMARY, hover_color="#1557b0",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            command=self._export_results,
        ).grid(row=12, column=0, padx=16, pady=(4, 4), sticky="ew")

        ctk.CTkButton(
            ctrl, text="🗑  Clear Log", height=34,
            fg_color="#f1f3f4", text_color="#202124",
            hover_color="#e8eaed", border_width=1, border_color="#e0e0e0",
            font=(FONT_FAMILY, FONT_SIZE_SMALL),
            command=self._clear_log,
        ).grid(row=13, column=0, padx=16, pady=(0, 12), sticky="ew")

        self._status_label = ctk.CTkLabel(
            ctrl, text="", font=(FONT_FAMILY, 10),
            text_color="#5f6368", wraplength=200,
        )
        self._status_label.grid(row=14, column=0, padx=16, pady=(0, 12))

        # Test log + chart
        log_card = ctk.CTkFrame(main, fg_color=COLOR_CARD_BG, corner_radius=12)
        log_card.grid(row=0, column=2, padx=(6, 0), sticky="nsew")
        log_card.grid_rowconfigure(1, weight=1)
        log_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(log_card, text="Test Log",
                     font=(FONT_FAMILY, FONT_SIZE_H3, "bold")
                     ).grid(row=0, column=0, sticky="w", padx=16, pady=(12, 4))

        self._log_scroll = ctk.CTkScrollableFrame(
            log_card, fg_color="#f8f9fa", corner_radius=8,
        )
        self._log_scroll.grid(row=1, column=0, padx=12, pady=(0, 8), sticky="nsew")

        # Chart area
        self._chart_card = ctk.CTkFrame(
            log_card, fg_color="#f8f9fa", corner_radius=8, height=160,
        )
        self._chart_card.grid(row=2, column=0, padx=12, pady=(0, 12), sticky="ew")
        self._chart_placeholder = ctk.CTkLabel(
            self._chart_card, text="Chart appears after tests",
            font=(FONT_FAMILY, FONT_SIZE_SMALL), text_color="#9aa0a6",
        )
        self._chart_placeholder.pack(expand=True)

    # ── Model ready ────────────────────────────────────────────────────────

    def _on_model_ready(self, success: bool, msg: str):
        if success:
            self._refresh_students()
            self._set_status("Model ready.", "success")
        else:
            self._set_status(f"Model error: {msg}", "error")

    def _refresh_students(self):
        students = self.student_svc.list_students()
        self._student_map = {
            f"{s.full_name} ({s.student_id})": s.id
            for s in students if s.has_embedding
        }
        vals = list(self._student_map.keys()) or ["(no enrolled students)"]
        self._student_menu.configure(values=vals)
        self._expected_var.set(vals[0])
        self._expected_student_id = (
            self._student_map.get(vals[0]) if self._student_map else None
        )

    def _on_student_select(self, val):
        self._expected_student_id = self._student_map.get(val)

    # ── Test camera ────────────────────────────────────────────────────────

    def _start_test(self):
        if not pipeline_manager.ready:
            messagebox.showwarning("Not Ready",
                                   "Model still loading.", parent=self)
            return
        self._stop_event.clear()
        self._running = True
        self._start_btn.configure(state="disabled")
        self._stop_btn.configure(state="normal")
        self._frame_times.clear()
        self._set_status("Camera running…", "info")
        threading.Thread(target=self._camera_loop, daemon=True).start()

    def _stop_test(self):
        self._stop_event.set()
        self._running = False
        time.sleep(0.1)
        if self._cap:
            self._cap.release()
            self._cap = None
        self._start_btn.configure(state="normal")
        self._stop_btn.configure(state="disabled")
        self._cam_label.configure(image=None, text="Press Start Test",
                                  text_color="#9aa0a6")
        self._photo = None
        if self._frame_times and len(self._frame_times) > 1:
            avg = (len(self._frame_times) - 1) / (
                self._frame_times[-1] - self._frame_times[0])
            self._fps_history.append(avg)
            self._update_metrics()
        self._set_status("Test stopped.", "info")

    def _camera_loop(self):
        try:
            cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_MSMF)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CAMERA_WIDTH)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
            self._cap = cap
            if not cap.isOpened():
                self.after(0, lambda: self._set_status(
                    "Cannot open camera.", "error"))
                return

            # Warm up — discard first frames until real image arrives
            for _ in range(10):
                cap.read()
                time.sleep(0.05)

            while self._running and not self._stop_event.is_set():
                ret, frame = cap.read()
                if not ret or frame is None:
                    time.sleep(0.02)
                    continue

                self._frame_times.append(time.time())
                if len(self._frame_times) > 60:
                    self._frame_times = self._frame_times[-60:]

                display = frame.copy()
                pipeline_faces = pipeline_manager.pipeline.process_frame(frame)

                for pf in pipeline_faces:
                    x1, y1, x2, y2 = pf.bbox
                    matched = pf.recognition.matched

                    if matched:
                        color = (34, 168, 83)
                        label = f"{pf.student_name} {pf.recognition.best_similarity:.0%}"
                        # Auto-log if we know the expected student
                        if self._expected_student_id is not None:
                            if pf.recognition.student_id == self._expected_student_id:
                                outcome = "correct"
                            else:
                                outcome = "false_accept"
                            self.after(0, lambda o=outcome: self._auto_log(o, pf))
                    else:
                        color = (60, 100, 220)
                        label = f"Unknown {pf.recognition.best_similarity:.0%}"
                        if self._expected_student_id is not None:
                            self.after(0, lambda p=pf: self._auto_log("false_reject", p))

                    cv2.rectangle(display, (x1, y1), (x2, y2), color, 2)
                    cv2.putText(display, label, (x1, max(y1 - 8, 14)),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 2, cv2.LINE_AA)

                if not pipeline_faces:
                    cv2.putText(display, "No face detected", (20, 36),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.7,
                                (80, 80, 80), 2, cv2.LINE_AA)

                # FPS overlay
                if len(self._frame_times) > 1:
                    fps = (len(self._frame_times) - 1) / (
                        self._frame_times[-1] - self._frame_times[0])
                    cv2.putText(display, f"FPS: {fps:.1f}",
                                (CAMERA_WIDTH - 100, 30),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                                (255, 255, 255), 2, cv2.LINE_AA)
                    self.after(0, lambda f=fps: self._metric_labels["fps"].configure(
                        text=f"{f:.1f}"))

                # Display
                rgb   = cv2.cvtColor(display, cv2.COLOR_BGR2RGB)
                w     = self._cam_label.winfo_width()
                h     = self._cam_label.winfo_height()
                if w < 10 or h < 10:
                    w, h = CAMERA_WIDTH, CAMERA_HEIGHT
                img   = Image.fromarray(rgb).resize((w, h))
                photo = ImageTk.PhotoImage(img)

                def _ui(p=photo):
                    try:
                        self._cam_label.configure(image=p, text="")
                        self._photo = p
                    except Exception:
                        pass
                self.after(0, _ui)
                time.sleep(0.03)

        except Exception as e:
            self.after(0, lambda: self._set_status(f"Camera error: {e}", "error"))
        finally:
            if self._cap:
                self._cap.release()
                self._cap = None
            self._running = False

    # ── Logging ────────────────────────────────────────────────────────────

    _last_auto_log = 0.0   # prevent logging same event many times per second

    def _auto_log(self, outcome: str, pf):
        now = time.time()
        if now - self._last_auto_log < 2.0:   # 2-second cooldown
            return
        EvaluationFrame._last_auto_log = now
        self._log_result(outcome, auto=True,
                         confidence=pf.recognition.best_similarity)

    def _log_result(self, outcome: str, auto: bool = False, confidence: float = 0.0):
        entry = {
            "time":      datetime.now().strftime("%H:%M:%S"),
            "scenario":  self._scenario_var.get(),
            "lighting":  self._lighting_var.get(),
            "expected":  self._expected_var.get(),
            "outcome":   outcome,
            "confidence": f"{confidence:.3f}" if confidence else "—",
            "auto":      "auto" if auto else "manual",
        }
        self._test_log.append(entry)

        if outcome == "correct":
            self._correct += 1
        elif outcome == "false_accept":
            self._incorrect += 1
        elif outcome == "false_reject":
            self._missed += 1

        self._update_metrics()
        self._add_log_row(entry)
        self._draw_chart()

    def _add_log_row(self, entry: dict):
        colors = {
            "correct":      "#e6f4ea",
            "false_accept": "#fef7e0",
            "false_reject": "#fce8e6",
        }
        icons = {
            "correct": "✅", "false_accept": "⚠️", "false_reject": "❌"
        }
        bg    = colors.get(entry["outcome"], "#f8f9fa")
        icon  = icons.get(entry["outcome"], "?")

        row = ctk.CTkFrame(self._log_scroll, fg_color=bg,
                           corner_radius=6, height=42)
        row.pack(fill="x", pady=2)
        row.pack_propagate(False)
        ctk.CTkLabel(
            row,
            text=f"{icon}  {entry['time']}  •  {entry['scenario']}",
            font=(FONT_FAMILY, FONT_SIZE_SMALL, "bold"),
            anchor="w",
        ).place(x=8, y=4)
        ctk.CTkLabel(
            row,
            text=f"{entry['lighting']}  •  conf: {entry['confidence']}  •  {entry['auto']}",
            font=(FONT_FAMILY, 10), text_color="#5f6368", anchor="w",
        ).place(x=8, y=22)

    # ── Metrics ────────────────────────────────────────────────────────────

    def _update_metrics(self):
        total = self._correct + self._incorrect + self._missed
        if total == 0:
            return

        accuracy = self._correct / total * 100
        far      = self._incorrect / total * 100
        frr      = self._missed    / total * 100

        self._metric_labels["accuracy"].configure(text=f"{accuracy:.1f}%")
        self._metric_labels["far"].configure(text=f"{far:.1f}%")
        self._metric_labels["frr"].configure(text=f"{frr:.1f}%")
        self._metric_labels["total"].configure(text=str(total))

    # ── Chart ──────────────────────────────────────────────────────────────

    def _draw_chart(self):
        if self._chart_canvas:
            self._chart_canvas.get_tk_widget().destroy()
            self._chart_canvas = None
        self._chart_placeholder.pack_forget()

        total = self._correct + self._incorrect + self._missed
        if total == 0:
            return

        fig, ax = plt.subplots(figsize=(3.5, 2.2), dpi=90)
        fig.patch.set_facecolor("#f8f9fa")
        ax.set_facecolor("#f8f9fa")

        labels = ["Correct", "False\nAccept", "False\nReject"]
        values = [self._correct, self._incorrect, self._missed]
        colors = ["#34a853", "#fbbc04", "#ea4335"]

        bars = ax.bar(labels, values, color=colors, width=0.5, edgecolor="white")
        for bar, val in zip(bars, values):
            ax.text(bar.get_x() + bar.get_width() / 2,
                    bar.get_height() + 0.05,
                    str(val), ha="center", va="bottom", fontsize=9)

        ax.set_ylabel("Count", fontsize=8)
        ax.set_title("Test Results", fontsize=9, pad=4)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)
        ax.tick_params(labelsize=8)
        fig.tight_layout(pad=1.0)

        canvas = FigureCanvasTkAgg(fig, master=self._chart_card)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        self._chart_canvas = canvas
        plt.close(fig)

    # ── Export ─────────────────────────────────────────────────────────────

    def _export_results(self):
        if not self._test_log:
            messagebox.showinfo("No Data",
                                "Run some tests first.", parent=self)
            return
        os.makedirs(EXPORTS_DIR, exist_ok=True)
        stamp    = datetime.now().strftime("%Y%m%d_%H%M%S")
        csv_path = os.path.join(EXPORTS_DIR, f"evaluation_{stamp}.csv")
        pdf_path = os.path.join(EXPORTS_DIR, f"evaluation_{stamp}.pdf")

        # CSV
        fieldnames = ["time", "scenario", "lighting", "expected",
                      "outcome", "confidence", "auto"]
        with open(csv_path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fieldnames)
            w.writeheader()
            w.writerows(self._test_log)

        # Summary PDF
        total    = self._correct + self._incorrect + self._missed
        accuracy = self._correct / total * 100 if total else 0
        far      = self._incorrect / total * 100 if total else 0
        frr      = self._missed / total * 100 if total else 0
        avg_fps  = (sum(self._fps_history) / len(self._fps_history)
                    if self._fps_history else 0)

        import pandas as pd
        summary_df = pd.DataFrame([
            {"Metric": "Total Tests",          "Value": total},
            {"Metric": "Correct Recognitions", "Value": self._correct},
            {"Metric": "False Acceptances",    "Value": self._incorrect},
            {"Metric": "False Rejections",     "Value": self._missed},
            {"Metric": "Accuracy (%)",         "Value": f"{accuracy:.1f}"},
            {"Metric": "False Acceptance Rate (%)", "Value": f"{far:.1f}"},
            {"Metric": "False Rejection Rate (%)",  "Value": f"{frr:.1f}"},
            {"Metric": "Average FPS",          "Value": f"{avg_fps:.1f}"},
        ])
        log_df = pd.DataFrame(self._test_log)

        from reports.pdf_generator import export_pdf
        export_pdf(summary_df,
                   title="Evaluation Summary — Automated Attendance System",
                   filename=f"evaluation_summary_{stamp}.pdf")
        export_pdf(log_df,
                   title="Detailed Test Log — Automated Attendance System",
                   filename=f"evaluation_log_{stamp}.pdf")

        messagebox.showinfo(
            "Exported",
            f"Results saved to exports/ folder:\n"
            f"  • evaluation_{stamp}.csv\n"
            f"  • evaluation_summary_{stamp}.pdf\n"
            f"  • evaluation_log_{stamp}.pdf",
            parent=self,
        )

    def _clear_log(self):
        if not messagebox.askyesno("Clear", "Clear all test results?", parent=self):
            return
        self._test_log.clear()
        self._correct = self._incorrect = self._missed = 0
        self._fps_history.clear()
        for w in self._log_scroll.winfo_children():
            w.destroy()
        for key in self._metric_labels:
            self._metric_labels[key].configure(text="—")
        if self._chart_canvas:
            self._chart_canvas.get_tk_widget().destroy()
            self._chart_canvas = None
        self._chart_placeholder.pack(expand=True)

    # ── Helpers ────────────────────────────────────────────────────────────

    def _set_status(self, msg: str, level: str = "info"):
        colors = {"info": "#5f6368", "success": "#34a853", "error": "#ea4335"}
        self._status_label.configure(
            text=msg, text_color=colors.get(level, "#5f6368"))
