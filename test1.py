import tkinter as tk
from tkinter import filedialog, scrolledtext, messagebox
import pdfplumber
import pandas as pd
import re
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from fuzzywuzzy import fuzz

# ---- GLOBAL STATE ----
state = {
    "step": 1,
    "user_data": {},
    "driver": None
}

# ---- LOGGING FUNCTION ----
def log(message):
    log_box.insert(tk.END, f"{message}\n")
    log_box.see(tk.END)

# ---- EXTRACT FROM PDF ----
def extract_from_pdf(path):
    data = {}
    with pdfplumber.open(path) as pdf:
        text = "\n".join(page.extract_text() for page in pdf.pages if page.extract_text())
        patterns = {
            "name": r"(?:Name|Full Name):?\s*(.*)",
            "email": r"[\w\.-]+@[\w\.-]+\.\w+",
            "phone": r"(\+?\d[\d\s\-\(\)]{7,})",
            "address": r"(?:Address|Location):?\s*(.*)"
        }
        for key, pattern in patterns.items():
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                data[key] = match.group(1).strip()
    return data

# ---- EXTRACT FROM EXCEL ----
def extract_from_excel(path):
    df = pd.read_excel(path)
    return df.iloc[0].to_dict()

# ---- BROWSER ----
def launch_browser(url):
    options = webdriver.ChromeOptions()
    options.add_argument("--disable-extensions")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    driver = webdriver.Chrome(options=options)
    driver.maximize_window()
    driver.get(url)
    return driver

# ---- FORM FIELDS DETECTION ----
def get_form_fields(driver):
    WebDriverWait(driver, 10).until(
        EC.presence_of_element_located((By.XPATH, "//input | //textarea | //select"))
    )
    fields = driver.find_elements(By.XPATH, "//input | //textarea | //select")
    return [{
        "element": field,
        "name": field.get_attribute("name"),
        "id": field.get_attribute("id"),
        "placeholder": field.get_attribute("placeholder"),
        "aria_label": field.get_attribute("aria-label")
    } for field in fields]

# ---- FIELD MATCHING ----
def match_fields(web_fields, user_data):
    mapping = {}
    for key, value in user_data.items():
        best_match = None
        highest_score = 0
        for field in web_fields:
            label = field["name"] or field["id"] or field["placeholder"] or field["aria_label"]
            if label:
                score = fuzz.ratio(key.lower(), label.lower())
                if score > highest_score:
                    highest_score = score
                    best_match = field
        if best_match:
            mapping[key] = (best_match, value)
            log(f"[MATCHED] {key} → {label} (score: {highest_score})")
    return mapping

# ---- FORM FILLING ----
def fill_form(mapping):
    for key, (field, value) in mapping.items():
        try:
            el = field["element"]
            el.clear()
            el.send_keys(str(value))
            log(f"[✓] Filled: {key} = {value}")
        except Exception as e:
            log(f"[!] Could not fill {key}: {e}")

# ---- NEXT BUTTON ----
def click_next(driver):
    try:
        next_btn = driver.find_element(By.XPATH, "//button[contains(text(),'Next') or contains(text(),'Continue')]")
        next_btn.click()
        log("[→] Clicked 'Next'")
        time.sleep(3)
    except:
        log("[!] No Next button found.")

# ---- FILL CURRENT STEP ----
def fill_next_page():
    driver = state["driver"]
    user_data = state["user_data"]
    log(f"\n--- STEP {state['step']} ---")
    set_status("Filling form...")
    fields = get_form_fields(driver)
    mapping = match_fields(fields, user_data)
    fill_form(mapping)
    state["step"] += 1
    click_next(driver)
    set_status("Waiting for next...")

# ---- AUTOMATION ENTRY ----
def start_automation():
    url = url_entry.get().strip()
    file_path = filedialog.askopenfilename(title="Select PDF or Excel")

    if not url or not file_path:
        log("[!] URL or file missing.")
        return

    set_status("Extracting data...")
    if file_path.endswith(".pdf"):
        user_data = extract_from_pdf(file_path)
    else:
        user_data = extract_from_excel(file_path)

    if not user_data:
        log("[!] No user data extracted.")
        return

    log(f"[✓] Extracted fields: {user_data}")
    set_status("Launching browser...")
    driver = launch_browser(url)

    state["driver"] = driver
    state["user_data"] = user_data
    state["step"] = 1

    fill_next_page()

# ---- CLEANUP ----
def close_app():
    if state["driver"]:
        state["driver"].quit()
    root.destroy()

def set_status(msg):
    status_label.config(text=msg)
    root.update()

# ---- GUI SETUP ----
root = tk.Tk()
root.title("⚙️ RPA Web Form Filler")

tk.Label(root, text="Website URL:").pack()
url_entry = tk.Entry(root, width=80)
url_entry.pack(pady=4)

tk.Button(root, text="📤 Upload & Start", command=start_automation).pack(pady=4)
tk.Button(root, text="▶ Next Step", command=fill_next_page).pack(pady=4)
tk.Button(root, text="❌ Exit", command=close_app).pack(pady=4)

status_label = tk.Label(root, text="Idle", fg="blue")
status_label.pack(pady=4)

tk.Label(root, text="Log:").pack()
log_box = scrolledtext.ScrolledText(root, width=100, height=20)
log_box.pack(padx=10, pady=5)

root.mainloop()
