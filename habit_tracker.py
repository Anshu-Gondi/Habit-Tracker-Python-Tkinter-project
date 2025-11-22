"""
Habit Tracker with Advanced Analytics Pack
Requirements:
    pip install customtkinter matplotlib

Single-file app using SQLite + customtkinter + matplotlib.
"""

import sqlite3
import customtkinter as ctk
from tkinter import ttk, messagebox
import tkinter.simpledialog as sd
from datetime import datetime, date, timedelta
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import math
import statistics

# -------------------- App Config --------------------
ctk.set_appearance_mode("System")
ctk.set_default_color_theme("green")

DB_FILE = "Habits_Analytics.db"

# -------------------- Database Setup --------------------
conn = sqlite3.connect(DB_FILE)
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS Habits (
    ID INTEGER PRIMARY KEY AUTOINCREMENT,
    NAME TEXT NOT NULL,
    CATEGORY TEXT,
    START_DATE TEXT
)
""")

cur.execute("""
CREATE TABLE IF NOT EXISTS HabitLogs (
    ID INTEGER PRIMARY KEY AUTOINCREMENT,
    HABIT_ID INTEGER NOT NULL,
    LOG_DATE TEXT NOT NULL
)
""")

conn.commit()

# -------------------- Helper / Business Logic --------------------

def today_iso():
    return date.today().isoformat()

def add_habit(name: str, category: str = "General"):
    cur.execute("INSERT INTO Habits (NAME, CATEGORY, START_DATE) VALUES (?,?,?)",
                (name.strip(), category.strip() if category else "General", today_iso()))
    conn.commit()
    load_habits()
    refresh_dashboard()

def get_habits(search=None):
    if search:
        cur.execute("SELECT * FROM Habits WHERE NAME LIKE ? OR CATEGORY LIKE ? ORDER BY ID DESC",
                    (f"%{search}%", f"%{search}%"))
    else:
        cur.execute("SELECT * FROM Habits ORDER BY ID DESC")
    return cur.fetchall()

def load_habits(search=None):
    for r in habit_tree.get_children():
        habit_tree.delete(r)
    for row in get_habits(search):
        habit_tree.insert("", "end", values=row)

def mark_completed_selected():
    sel = habit_tree.selection()
    if not sel:
        messagebox.showerror("Error", "Select a habit!")
        return
    habit_id = habit_tree.item(sel[0])["values"][0]
    mark_completed(habit_id)

def mark_completed(habit_id:int):
    d = today_iso()
    cur.execute("SELECT 1 FROM HabitLogs WHERE HABIT_ID=? AND LOG_DATE=?", (habit_id, d))
    if cur.fetchone():
        messagebox.showinfo("Already Done", "Already marked completed today.")
        return
    cur.execute("INSERT INTO HabitLogs (HABIT_ID, LOG_DATE) VALUES (?,?)", (habit_id, d))
    conn.commit()
    load_habits()
    refresh_dashboard()
    messagebox.showinfo("Logged", "Habit marked completed for today.")

def delete_habit():
    sel = habit_tree.selection()
    if not sel:
        messagebox.showerror("Error", "Select a habit to delete!")
        return
    values = habit_tree.item(sel[0])["values"]
    if not messagebox.askyesno("Confirm", f"Delete habit '{values[1]}' and all its logs?"):
        return
    cur.execute("DELETE FROM Habits WHERE ID=?", (values[0],))
    cur.execute("DELETE FROM HabitLogs WHERE HABIT_ID=?", (values[0],))
    conn.commit()
    load_habits()
    refresh_dashboard()

def search_habits():
    q = sd.askstring("Search", "Enter name or category:")
    if q is not None:
        load_habits(q.strip())

# -------------------- Analytics Helpers --------------------

def habit_logs(habit_id:int):
    cur.execute("SELECT LOG_DATE FROM HabitLogs WHERE HABIT_ID=? ORDER BY LOG_DATE", (habit_id,))
    return [datetime.strptime(r[0], "%Y-%m-%d").date() for r in cur.fetchall()]

def all_habits_with_stats():
    # returns list of (id, name, category, start_date, completions, days_active, completion_rate, current_streak)
    rows = get_habits()
    out = []
    for r in rows:
        hid, name, cat, start = r
        logs = habit_logs(hid)
        completions = len(logs)
        start_date = datetime.strptime(start, "%Y-%m-%d").date() if start else (logs[0] if logs else date.today())
        days_active = (date.today() - start_date).days + 1
        completion_rate = (completions / days_active) if days_active > 0 else 0
        # compute current streak
        streak = 0
        if logs:
            logs_sorted = sorted(set(logs))
            today_d = date.today()
            i = 0
            while True:
                check_day = today_d - timedelta(days=i)
                if check_day in logs_sorted:
                    streak += 1
                    i += 1
                else:
                    break
        out.append((hid, name, cat, start_date.isoformat(), completions, days_active, round(completion_rate*100,2), streak))
    return out

def overall_completion_rate():
    cur.execute("SELECT COUNT(*) FROM HabitLogs")
    total_logs = cur.fetchone()[0] or 0
    cur.execute("SELECT MIN(START_DATE) FROM Habits")
    row = cur.fetchone()
    if row and row[0]:
        earliest = datetime.strptime(row[0], "%Y-%m-%d").date()
    else:
        earliest = date.today()
    days = (date.today() - earliest).days + 1
    cur.execute("SELECT COUNT(*) FROM Habits")
    habit_count = cur.fetchone()[0] or 0
    total_possible = days * habit_count if habit_count > 0 else 1
    rate = (total_logs / total_possible) * 100
    return round(rate,2)

def today_incomplete_tasks():
    cur.execute("SELECT ID, NAME FROM Habits")
    rows = cur.fetchall()
    incomplete = []
    for hid, name in rows:
        cur.execute("SELECT 1 FROM HabitLogs WHERE HABIT_ID=? AND LOG_DATE=?", (hid, today_iso()))
        if not cur.fetchone():
            incomplete.append((hid, name))
    return incomplete

# -------------------- Charts --------------------

def show_category_pie():
    # Pie of completions by category
    cur.execute("""
        SELECT H.CATEGORY, COUNT(L.ID) FROM Habits H 
        LEFT JOIN HabitLogs L ON H.ID = L.HABIT_ID
        GROUP BY H.CATEGORY
    """)
    data = cur.fetchall()
    labels = [d[0] or "General" for d in data]
    sizes = [d[1] for d in data]
    if sum(sizes) == 0:
        messagebox.showinfo("No data", "No completions logged yet.")
        return
    plt.figure(figsize=(6,5))
    plt.pie(sizes, labels=labels, autopct="%1.1f%%", startangle=140)
    plt.title("Completions by Category")
    plt.tight_layout()
    plt.show()

def show_monthly_consistency(habit_id:int = None):
    # If habit_id None -> overall monthly completions, else per habit
    today = date.today()
    months = []
    counts = []
    # gather last 12 months
    for i in range(11, -1, -1):
        m = (today.replace(day=1) - timedelta(days=1)).replace(day=1) - timedelta(days=0)  # helper below
    # simpler approach: build month list manually
    months = []
    for i in range(11,-1,-1):
        y = (today.year*12 + today.month -1 - i)
        yr = y // 12
        mo = y % 12 + 1
        months.append((yr, mo))
    counts = []
    for (yr, mo) in months:
        start = date(yr, mo, 1)
        if mo == 12:
            end = date(yr+1, 1, 1) - timedelta(days=1)
        else:
            end = date(yr, mo+1, 1) - timedelta(days=1)
        if habit_id:
            cur.execute("SELECT COUNT(*) FROM HabitLogs WHERE HABIT_ID=? AND LOG_DATE BETWEEN ? AND ?",
                        (habit_id, start.isoformat(), end.isoformat()))
        else:
            cur.execute("SELECT COUNT(*) FROM HabitLogs WHERE LOG_DATE BETWEEN ? AND ?",
                        (start.isoformat(), end.isoformat()))
        counts.append(cur.fetchone()[0] or 0)
    # plot
    labels = [f"{yr}-{mo:02d}" for (yr,mo) in months]
    plt.figure(figsize=(8,4))
    plt.plot(labels, counts, marker="o")
    title = "Monthly Completions"
    if habit_id:
        cur.execute("SELECT NAME FROM Habits WHERE ID=?", (habit_id,))
        row = cur.fetchone()
        if row:
            title = f"Monthly Completions - {row[0]}"
    plt.title(title)
    plt.xlabel("Month")
    plt.ylabel("Completions")
    plt.xticks(rotation=45)
    plt.tight_layout()
    plt.show()

def show_github_style_heatmap(habit_id:int):
    # show last 90 days in a grid of weeks x weekdays
    logs = set(habit_logs(habit_id))
    if not logs:
        messagebox.showinfo("No data", "No logs for this habit.")
        return
    today = date.today()
    days = 90
    start = today - timedelta(days=days-1)
    # build list of dates
    date_list = [start + timedelta(days=i) for i in range(days)]
    # group into weeks (columns) with weekday rows Mon(0) - Sun(6)
    weeks = math.ceil(days/7)
    heat = [[0]*weeks for _ in range(7)]
    for idx, d in enumerate(date_list):
        week = idx // 7
        wd = d.weekday()  # Monday=0
        heat[wd][week] = 1 if d in logs else 0
    # plot: use imshow with origin='lower' and aspect='auto'
    plt.figure(figsize=(weeks*0.25 + 2, 3))
    plt.imshow(heat, interpolation='nearest', cmap='Greens', aspect='auto', origin='lower')
    plt.title("Last 90 days (green = completed)")
    plt.yticks(range(7), ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"])
    plt.xticks([])
    plt.tight_layout()
    plt.show()

# -------------------- Dashboard & UI --------------------

app = ctk.CTk()
app.title("Habit Tracker — Analytics Pack")
app.geometry("1100x650")

# layout: sidebar left + main right
app.grid_columnconfigure(1, weight=1)
app.grid_rowconfigure(0, weight=1)

sidebar = ctk.CTkFrame(app, width=220, corner_radius=0)
sidebar.grid(row=0, column=0, sticky="nsew")
sidebar.grid_rowconfigure(6, weight=1)

main = ctk.CTkFrame(app, corner_radius=8)
main.grid(row=0, column=1, sticky="nsew", padx=12, pady=12)
main.grid_rowconfigure(1, weight=1)
main.grid_columnconfigure(0, weight=1)

# Sidebar buttons
def switch_to_dashboard():
    show_dashboard()
def switch_to_habits():
    show_habits_view()
def switch_to_analytics():
    show_analytics_view()

ctk.CTkLabel(sidebar, text="Tracker", font=ctk.CTkFont(20, weight="bold")).pack(pady=(14,6))
ctk.CTkButton(sidebar, text="Dashboard", command=switch_to_dashboard).pack(fill="x", padx=12, pady=6)
ctk.CTkButton(sidebar, text="Habits", command=switch_to_habits).pack(fill="x", padx=12, pady=6)
ctk.CTkButton(sidebar, text="Analytics", command=switch_to_analytics).pack(fill="x", padx=12, pady=6)

ctk.CTkButton(sidebar, text="Add Habit", fg_color="#4CAF50", command=lambda: prompt_add_habit()).pack(fill="x", padx=12, pady=(20,4))
ctk.CTkButton(sidebar, text="Search Habits", command=lambda: search_habits()).pack(fill="x", padx=12, pady=4)
ctk.CTkButton(sidebar, text="Category Pie", command=show_category_pie).pack(fill="x", padx=12, pady=4)

# Dashboard frame (stacked)
dashboard_frame = ctk.CTkFrame(main, corner_radius=8)
habits_frame = ctk.CTkFrame(main, corner_radius=8)
analytics_frame = ctk.CTkFrame(main, corner_radius=8)

for f in (dashboard_frame, habits_frame, analytics_frame):
    f.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
    f.grid_rowconfigure(1, weight=1)
    f.grid_columnconfigure(0, weight=1)

# ---------------- Dashboard Content ----------------
def clear_frame(frame):
    for child in frame.winfo_children():
        child.destroy()

def refresh_dashboard():
    # Repopulate dashboard content
    clear_frame(dashboard_frame)
    ctk.CTkLabel(dashboard_frame, text="Dashboard", font=ctk.CTkFont(20, weight="bold")).grid(row=0, column=0, sticky="w", padx=12, pady=(12,6))
    # left column: summary cards
    left_card = ctk.CTkFrame(dashboard_frame, corner_radius=8)
    left_card.grid(row=1, column=0, sticky="nsew", padx=12, pady=8)
    left_card.grid_columnconfigure(0, weight=1)
    # cards inside
    # Today's tasks
    incompletes = today_incomplete_tasks()
    txt = "\n".join([f"- {n}" for (_, n) in incompletes]) if incompletes else "All done! No pending habits for today."
    ctk.CTkLabel(left_card, text="Today's Pending", font=ctk.CTkFont(14, weight="bold")).pack(anchor="w", padx=12, pady=(12,4))
    ctk.CTkTextbox(left_card, width=600, height=100, fg_color="#1f6f4f", corner_radius=8, state="normal").pack(padx=12, pady=(0,12))
    # Because CTkTextbox doesn't allow simple set text easily, we'll instead use a label with wrap
    for w in left_card.winfo_children():
        w.destroy()
    ctk.CTkLabel(left_card, text="Today's Pending", font=ctk.CTkFont(14, weight="bold")).pack(anchor="w", padx=12, pady=(12,4))
    ctk.CTkLabel(left_card, text=txt, wraplength=600, justify="left").pack(anchor="w", padx=12, pady=(0,12))
    # Summary metrics
    metrics = ctk.CTkFrame(dashboard_frame, corner_radius=8)
    metrics.grid(row=1, column=1, sticky="nsew", padx=12, pady=8)
    metrics.grid_columnconfigure((0,1), weight=1)
    # Overall completion rate
    rate = overall_completion_rate()
    ctk.CTkLabel(metrics, text="Overall Completion Rate", font=ctk.CTkFont(14, weight="bold")).grid(row=0, column=0, sticky="w", padx=12, pady=(12,4))
    ctk.CTkLabel(metrics, text=f"{rate}%").grid(row=1, column=0, sticky="w", padx=12)
    # Best habits ranking (top 5)
    ctk.CTkLabel(metrics, text="Top Habits (by completion %)", font=ctk.CTkFont(14, weight="bold")).grid(row=2, column=0, sticky="w", padx=12, pady=(12,4))
    stats = all_habits_with_stats()
    stats_sorted = sorted(stats, key=lambda x: x[6], reverse=True)
    top5 = stats_sorted[:5]
    if top5:
        for i, s in enumerate(top5, start=1):
            _, name, cat, _, completions, days_active, comp_rate, streak = s
            ctk.CTkLabel(metrics, text=f"{i}. {name} — {comp_rate}% ({completions}/{days_active})").grid(row=2+i, column=0, sticky="w", padx=12)
    else:
        ctk.CTkLabel(metrics, text="No habits yet").grid(row=3, column=0, sticky="w", padx=12)

    # Streak summary (best streak)
    ctk.CTkLabel(metrics, text="Streaks", font=ctk.CTkFont(14, weight="bold")).grid(row=9, column=0, sticky="w", padx=12, pady=(12,4))
    if stats:
        best = max(stats, key=lambda x: x[7])
        if best[7] > 0:
            ctk.CTkLabel(metrics, text=f"Best streak: {best[1]} — {best[7]} days").grid(row=10, column=0, sticky="w", padx=12)
        else:
            ctk.CTkLabel(metrics, text="No streaks yet").grid(row=10, column=0, sticky="w", padx=12)
    else:
        ctk.CTkLabel(metrics, text="No habits yet").grid(row=10, column=0, sticky="w", padx=12)

# ---------------- Habits View ----------------
def show_habits_view():
    dashboard_frame.grid_forget()
    analytics_frame.grid_forget()
    habits_frame.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
    clear_frame(habits_frame)
    ctk.CTkLabel(habits_frame, text="Habits", font=ctk.CTkFont(20, weight="bold")).grid(row=0, column=0, sticky="w", padx=12, pady=(12,6))
    # top controls
    controls = ctk.CTkFrame(habits_frame, fg_color="transparent")
    controls.grid(row=1, column=0, sticky="ew", padx=12, pady=(0,8))
    controls.grid_columnconfigure((0,1,2,3), weight=1)
    ctk.CTkButton(controls, text="Add Habit", command=lambda: prompt_add_habit()).grid(row=0,column=0, padx=6)
    ctk.CTkButton(controls, text="Mark Completed", command=mark_completed_selected).grid(row=0,column=1, padx=6)
    ctk.CTkButton(controls, text="Delete Habit", fg_color="#ff6b6b", command=delete_habit).grid(row=0,column=2, padx=6)
    ctk.CTkButton(controls, text="Search", command=search_habits).grid(row=0,column=3, padx=6)
    # treeview area (reuse habit_tree)
    tree_frame = ctk.CTkFrame(habits_frame, fg_color="transparent")
    tree_frame.grid(row=2, column=0, sticky="nsew", padx=12, pady=(0,12))
    habits_frame.grid_rowconfigure(2, weight=1)
    habits_frame.grid_columnconfigure(0, weight=1)
    # configure and pack tree
    global habit_tree  # habit_tree created earlier? ensure exists
    columns = ("ID", "Name", "Category", "Start Date")
    style = ttk.Style()
    style.configure("Treeview", rowheight=26)
    habit_tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse")
    for col in columns:
        habit_tree.heading(col, text=col)
        habit_tree.column(col, anchor="center")
    vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=habit_tree.yview)
    habit_tree.configure(yscrollcommand=vsb.set)
    habit_tree.grid(row=0, column=0, sticky="nsew")
    vsb.grid(row=0, column=1, sticky="ns")
    tree_frame.grid_rowconfigure(0, weight=1)
    tree_frame.grid_columnconfigure(0, weight=1)
    load_habits()

# ---------------- Analytics View ----------------
def show_analytics_view():
    dashboard_frame.grid_forget()
    habits_frame.grid_forget()
    analytics_frame.grid(row=0, column=0, sticky="nsew", padx=6, pady=6)
    clear_frame(analytics_frame)
    ctk.CTkLabel(analytics_frame, text="Analytics", font=ctk.CTkFont(20, weight="bold")).grid(row=0, column=0, sticky="w", padx=12, pady=(12,6))
    # controls
    controls = ctk.CTkFrame(analytics_frame, fg_color="transparent")
    controls.grid(row=1, column=0, sticky="ew", padx=12, pady=(0,8))
    controls.grid_columnconfigure((0,1,2,3,4), weight=1)
    ctk.CTkButton(controls, text="Heatmap (Selected)", command=lambda: analytics_heatmap()).grid(row=0,column=0, padx=6)
    ctk.CTkButton(controls, text="Monthly Consistency (Selected)", command=lambda: analytics_monthly_consistency()).grid(row=0,column=1, padx=6)
    ctk.CTkButton(controls, text="Monthly Consistency (Overall)", command=lambda: show_monthly_consistency(None)).grid(row=0,column=2, padx=6)
    ctk.CTkButton(controls, text="Category Pie", command=show_category_pie).grid(row=0,column=3, padx=6)
    ctk.CTkButton(controls, text="Refresh", command=lambda: None).grid(row=0,column=4, padx=6)
    # explanation / help
    ctk.CTkLabel(analytics_frame, text="Select a habit in Habits view and then use the 'Heatmap (Selected)' or 'Monthly Consistency (Selected)'.").grid(row=2, column=0, sticky="w", padx=12, pady=(8,12))

def analytics_heatmap():
    # ensure selection exists in habit_tree
    sel = habit_tree.selection()
    if not sel:
        messagebox.showerror("Error", "Switch to Habits view and select a habit first.")
        return
    hid = habit_tree.item(sel[0])["values"][0]
    show_github_style_heatmap(hid)

def analytics_monthly_consistency():
    sel = habit_tree.selection()
    if not sel:
        messagebox.showerror("Error", "Switch to Habits view and select a habit first.")
        return
    hid = habit_tree.item(sel[0])["values"][0]
    show_monthly_consistency(hid)

# ------------------ Utility Prompts ------------------
def prompt_add_habit():
    name = sd.askstring("New Habit", "Enter habit name:")
    if not name:
        return
    cat = sd.askstring("Category (optional)", "Enter category (optional):")
    add_habit(name, cat or "General")

# ------------------ Initial Setup ------------------
# create initial habit_tree if not created
columns = ("ID", "Name", "Category", "Start Date")
style = ttk.Style()
style.configure("Treeview", rowheight=26)

habit_tree = ttk.Treeview(app, columns=columns, show="headings", selectmode="browse")
for col in columns:
    habit_tree.heading(col, text=col)
    habit_tree.column(col, anchor="center")

# Start in dashboard
refresh_dashboard()
show_dashboard = lambda: (dashboard_frame.grid(row=0, column=0, sticky="nsew", padx=6, pady=6), habits_frame.grid_forget(), analytics_frame.grid_forget(), refresh_dashboard())
show_dashboard()

# Make sure habits view elements exist by loading once
show_habits_view()
show_dashboard()  # return to dashboard by default

app.mainloop()
