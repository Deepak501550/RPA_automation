import tkinter as tk
from tkinter import filedialog, scrolledtext
import pdfplumber
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from fuzzywuzzy import fuzz
import time

# Global state
state = {
    "step": 1,
    "user_data": {},
    "driver": None
}

# Logging in GUI
def log(message):
    log_box.insert(tk.END, f"{message}\n")
    log_box.see(tk.END)

# Extract from PDF
def extract_from_pdf(path):
    data = {}
    with pdfplumber.open(path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                for line in text.split("\n"):
                    if ':' in line:
                        key, value = line.split(":", 1)
                        data[key.strip().lower()] = value.strip()
    return data

# Extract from Excel
def extract_from_excel(path):
    df = pd.read_excel(path)
    return df.iloc[0].to_dict()

# Launch browser
def launch_browser(url):
    options = webdriver.ChromeOptions()
    options.add_argument("--ignore-certificate-errors")
    options.add_argument("--disable-gpu")
    options.add_argument("--no-sandbox")
    options.add_argument("--incognito")
    options.add_argument("--log-level=3")
    driver = webdriver.Chrome(options=options)
    driver.maximize_window()
    driver.get(url)
    time.sleep(3)
    return driver

# Get form fields
def get_form_fields(driver):
    fields = driver.find_elements(By.XPATH, "//input | //textarea | //select")
    field_data = []
    for field in fields:
        field_data.append({
            "element": field,
            "name": field.get_attribute("name"),
            "id": field.get_attribute("id"),
            "placeholder": field.get_attribute("placeholder"),
            "aria_label": field.get_attribute("aria-label")
        })
    return field_data

# Match fields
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
            log(f"[MATCH] '{key}' → '{label}'")
    return mapping

# Fill form
def fill_form(mapping):
    for key, (field, value) in mapping.items():
        try:
            el = field["element"]
            el.clear()
            el.send_keys(str(value))
            log(f"[✓] Filled: {key} → {value}")
        except Exception as e:
            log(f"[!] Failed to fill {key}: {e}")

# Click Next
def click_next(driver):
    try:
        next_btn = driver.find_element(By.XPATH, "//button[contains(text(),'Next') or contains(text(),'Continue')]")
        next_btn.click()
        log("[→] Clicked 'Next'")
        time.sleep(3)
    except Exception as e:
        log("[!] Next button not found or failed: " + str(e))

# Fill next page
def fill_next_page():
    driver = state["driver"]
    user_data = state["user_data"]
    log(f"\n--- STEP {state['step']} ---")

    set_status("Scanning and Filling...")
    web_fields = get_form_fields(driver)
    mapping = match_fields(web_fields, user_data)
    fill_form(mapping)

    state["step"] += 1

    click_next(driver)
    set_status("Waiting for user to continue...")

# Start automation
def start_automation():
    url = url_entry.get()
    file_path = filedialog.askopenfilename(title="Select PDF or Excel")

    if not url or not file_path:
        log("[!] Please provide a valid URL and upload a file.")
        return

    set_status("Parsing client data...")
    if file_path.endswith(".pdf"):
        user_data = extract_from_pdf(file_path)
    else:
        user_data = extract_from_excel(file_path)

    log(f"[✓] Data Loaded: {len(user_data)} fields")
    set_status("Launching browser...")

    driver = launch_browser(url)

    state["driver"] = driver
    state["user_data"] = user_data
    state["step"] = 1

    log(f"[✓] Browser launched and opened: {url}")
    set_status("Auto-filling first page...")

    fill_next_page()

# Cleanup
def close_app():
    if state["driver"]:
        state["driver"].quit()
    root.destroy()

# Status
def set_status(msg):
    status_label.config(text=msg)
    root.update()

# GUI
root = tk.Tk()
root.title("🧠 RPA Form Filler with GUI")

tk.Label(root, text="Website URL:").pack(pady=5)
url_entry = tk.Entry(root, width=70)
url_entry.pack(pady=5)

tk.Button(root, text="📁 Upload Data & Start", command=start_automation).pack(pady=6)
tk.Button(root, text="▶ Fill Next Page", command=fill_next_page).pack(pady=6)
tk.Button(root, text="❌ Exit", command=close_app).pack(pady=6)

status_label = tk.Label(root, text="Ready", fg="blue")
status_label.pack(pady=5)

tk.Label(root, text="Log:").pack()
log_box = scrolledtext.ScrolledText(root, width=80, height=20)
log_box.pack(padx=10, pady=5)

root.mainloop()
