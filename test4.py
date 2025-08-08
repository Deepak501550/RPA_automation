import tkinter as tk
from tkinter import filedialog, scrolledtext, messagebox, ttk
import pdfplumber
import pandas as pd
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from fuzzywuzzy import fuzz, process
import time
import threading
from queue import Queue
import os

class RPAAutomator:
    def __init__(self, root):
        self.root = root
        self.state = {
            "step": 1,
            "user_data": {},
            "driver": None,
            "running": False,
            "message_queue": Queue()
        }
        
        self.setup_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.close_app)
        self.check_messages()

    def setup_ui(self):
        self.root.title("🧠 Smart RPA Form Filler")
        
        # Main frame
        main_frame = tk.Frame(self.root, padx=10, pady=10)
        main_frame.pack(fill=tk.BOTH, expand=True)
        
        # URL Section
        url_frame = tk.Frame(main_frame)
        url_frame.pack(fill=tk.X, pady=5)
        tk.Label(url_frame, text="Website URL:").pack(side=tk.LEFT)
        self.url_entry = tk.Entry(url_frame, width=70)
        self.url_entry.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)
        
        # Options Frame
        options_frame = tk.Frame(main_frame)
        options_frame.pack(fill=tk.X, pady=5)
        
        self.headless_var = tk.BooleanVar()
        tk.Checkbutton(options_frame, text="Headless Mode", variable=self.headless_var).pack(side=tk.LEFT, padx=5)
        
        self.auto_next_var = tk.BooleanVar(value=True)
        tk.Checkbutton(options_frame, text="Auto Next Page", variable=self.auto_next_var).pack(side=tk.LEFT, padx=5)
        
        # Button Frame
        button_frame = tk.Frame(main_frame)
        button_frame.pack(fill=tk.X, pady=5)
        
        tk.Button(button_frame, text="📁 Upload Data & Start", command=self.start_automation).pack(side=tk.LEFT, padx=5)
        self.next_btn = tk.Button(button_frame, text="▶ Fill Next Page", command=self.fill_next_page, state=tk.DISABLED)
        self.next_btn.pack(side=tk.LEFT, padx=5)
        tk.Button(button_frame, text="❌ Exit", command=self.close_app).pack(side=tk.LEFT, padx=5)
        
        # Status Frame
        status_frame = tk.Frame(main_frame)
        status_frame.pack(fill=tk.X, pady=5)
        
        self.status_label = tk.Label(status_frame, text="Ready", fg="blue")
        self.status_label.pack(side=tk.LEFT)
        
        self.progress = ttk.Progressbar(status_frame, mode='determinate')
        self.progress.pack(side=tk.RIGHT, fill=tk.X, expand=True)
        self.progress.pack_forget()
        
        # Log Frame
        log_frame = tk.Frame(main_frame)
        log_frame.pack(fill=tk.BOTH, expand=True)
        
        tk.Label(log_frame, text="Activity Log:").pack(anchor=tk.W)
        self.log_box = scrolledtext.ScrolledText(log_frame, width=80, height=20)
        self.log_box.pack(fill=tk.BOTH, expand=True)
    
    def log(self, message):
        """Thread-safe logging"""
        self.state["message_queue"].put(message)
    
    def check_messages(self):
        """Process messages from queue"""
        while not self.state["message_queue"].empty():
            message = self.state["message_queue"].get()
            self.log_box.insert(tk.END, f"{message}\n")
            self.log_box.see(tk.END)
        self.root.after(100, self.check_messages)
    
    def set_status(self, msg, progress=None):
        """Update status label and optionally show progress bar"""
        self.status_label.config(text=msg)
        if progress is not None:
            self.progress.pack(side=tk.RIGHT, fill=tk.X, expand=True)
            self.progress['value'] = progress
        else:
            self.progress.pack_forget()
        self.root.update()
    
    def extract_from_pdf(self, path):
        """Extract only known relevant fields from PDF."""
        data = {}
        # Define expected fields (customize as needed)
        expected_fields = {
            "first name", "last name", "address", "city", "state",
            "zip code", "email", "phone", "dob", "date of birth",
            "ssn", "social security number", "employer", "income",
            "department", "employee id", "gross pay", "classification",
            "pay period", "issue date", "employee name"
            # Add any other keys you want to capture
        }
        try:
            with pdfplumber.open(path) as pdf:
                total_pages = len(pdf.pages)
                for i, page in enumerate(pdf.pages):
                    try:
                        text = page.extract_text()
                        if text:
                            for line in text.split("\n"):
                                if ':' in line:
                                    parts = line.split(":", 1)
                                    if len(parts) == 2:
                                        key, value = parts
                                        key_clean = key.strip().lower()
                                        
                                        # Direct match
                                        if key_clean in expected_fields:
                                            data[key_clean] = value.strip()
                                        else:
                                            # Fuzzy match against expected fields
                                            match, score = process.extractOne(key_clean, expected_fields)
                                            if score >= 80:  # Threshold, adjust as needed
                                                data[match] = value.strip()
                        self.set_status(f"Processing PDF page {i+1}/{total_pages} 🎯", (i+1)/total_pages*100)
                    except Exception as e:
                        self.log(f"⚠️ Error processing PDF page {i+1}: {str(e)}")
                        continue
            return data
        except Exception as e:
            self.log(f"⚠️ PDF file error: {str(e)}")
            messagebox.showerror("PDF Error", f"Failed to process PDF: {str(e)}")
            return None
    
    def extract_from_excel(self, path):
        """Improved Excel extraction with error handling"""
        try:
            df = pd.read_excel(path)
            if not df.empty:
                return df.iloc[0].to_dict()
            self.log("[!] Excel file is empty")
            return None
        except Exception as e:
            self.log(f"[!] Excel file error: {str(e)}")
            messagebox.showerror("Excel Error", f"Failed to process Excel: {str(e)}")
            return None
    
    def launch_browser(self, url):
        """Improved browser launch with more options"""
        options = webdriver.ChromeOptions()
        options.add_argument("--ignore-certificate-errors")
        options.add_argument("--disable-gpu")
        options.add_argument("--no-sandbox")
        options.add_argument("--incognito")
        options.add_argument("--log-level=3")
        
        if self.headless_var.get():
            options.add_argument("--headless=new")
        
        try:
            # Try to find chromedriver in PATH or specify path
            try:
                driver = webdriver.Chrome(options=options)
            except:
                # Fallback to explicit path if needed
                chromedriver_path = os.path.join(os.getcwd(), 'chromedriver')
                driver = webdriver.Chrome(executable_path=chromedriver_path, options=options)
            
            driver.maximize_window()
            driver.implicitly_wait(5)
            
            try:
                driver.get(url)
                WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
                self.log(f"✅ Browser launched: {url}")
                return driver
            except Exception as e:
                self.log(f"⚠️ Failed to load URL: {str(e)}")
                driver.quit()
                return None
                
        except Exception as e:
            self.log(f"⚠️ Browser launch failed: {str(e)}")
            messagebox.showerror("Browser Error", 
                "Failed to launch browser. Ensure Chrome and ChromeDriver are installed.\n"
                f"Error: {str(e)}")
            return None
    
    def get_form_fields(self, driver):
        """More comprehensive field detection"""
        try:
            # Wait for form to be present
            WebDriverWait(driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//form | //input | //textarea | //select"))
            )
            
            # Get all potential form elements
            fields = driver.find_elements(By.XPATH, "//input[not(@type='hidden')] | //textarea | //select")
            field_data = []
            
            for field in fields:
                try:
                    field_data.append({
                        "element": field,
                        "name": field.get_attribute("name") or "",
                        "id": field.get_attribute("id") or "",
                        "placeholder": field.get_attribute("placeholder") or "",
                        "aria_label": field.get_attribute("aria-label") or "",
                        "label_text": self.get_field_label_text(driver, field)
                    })
                except Exception as e:
                    self.log(f"⚠️ Error processing field: {str(e)}")
                    continue
            
            return field_data
        except Exception as e:
            self.log(f"⚠️ Field detection error: {str(e)}")
            return []
    
    def get_field_label_text(self, driver, field):
        """Get associated label text for a field"""
        try:
            # Try to find label by 'for' attribute
            field_id = field.get_attribute("id")
            if field_id:
                try:
                    label = driver.find_element(By.XPATH, f"//label[@for='{field_id}']")
                    if label:
                        return label.text.strip()
                except:
                    pass
            
            # Try to find parent label
            try:
                parent_label = field.find_element(By.XPATH, "./ancestor::label")
                if parent_label:
                    return parent_label.text.strip()
            except:
                pass
            
            # Try to find preceding label
            try:
                preceding_label = field.find_element(By.XPATH, "./preceding::label[1]")
                if preceding_label:
                    return preceding_label.text.strip()
            except:
                pass
                
        except Exception as e:
            self.log(f"⚠️ Label detection error: {str(e)}")
        return ""
    
    def match_fields(self, web_fields, user_data):
        """Improved field matching with multiple strategies"""
        mapping = {}
        unmatched = []
        
        for key, value in user_data.items():
            best_match = None
            highest_score = 0
            best_strategy = ""
            
            # Try different matching strategies
            for field in web_fields:
                # Skip fields without any identifiers
                if not any([field["name"], field["label_text"], field["placeholder"]]):
                    continue
                
                # Strategy 1: Match against name
                if field["name"]:
                    score = fuzz.ratio(key.lower(), field["name"].lower())
                    if score > highest_score and score > 60:
                        highest_score = score
                        best_match = field
                        best_strategy = f"name '{field['name']}'"
                
                # Strategy 2: Match against label text
                if field["label_text"]:
                    score = fuzz.ratio(key.lower(), field["label_text"].lower())
                    if score > highest_score and score > 60:
                        highest_score = score
                        best_match = field
                        best_strategy = f"label '{field['label_text']}'"
                
                # Strategy 3: Match against placeholder
                if field["placeholder"]:
                    score = fuzz.ratio(key.lower(), field["placeholder"].lower())
                    if score > highest_score and score > 60:
                        highest_score = score
                        best_match = field
                        best_strategy = f"placeholder '{field['placeholder']}'"
            
            if best_match:
                mapping[key] = (best_match, value)
                self.log(f"✅ [MATCH] '{key}' → {best_strategy} (score: {highest_score})")
            else:
                unmatched.append(key)
                self.log(f"⚠️ [!] No match found for: '{key}'")
        
        if unmatched:
            self.log(f"\n⚠️ [!] Warning: {len(unmatched)} fields couldn't be matched automatically")
        
        return mapping
    
    def fill_form(self, mapping):
        """Improved form filling with validation"""
        success_count = 0
        for key, (field, value) in mapping.items():
            try:
                el = field["element"]
                
                # Scroll element into view
                self.state["driver"].execute_script("arguments[0].scrollIntoView({block: 'center'});", el)
                time.sleep(0.2)
                
                el.clear()
                el.send_keys(str(value))
                
                # Verify the value was set
                current_value = el.get_attribute("value")
                if current_value == str(value):
                    self.log(f"✅ [✓] Filled: {key} → {value}")
                    success_count += 1
                else:
                    self.log(f"⚠️ [!] Verification failed for {key} (expected: '{value}', got: '{current_value}')")
            except Exception as e:
                self.log(f"⚠️ [!] Failed to fill {key}: {str(e)}")
        
        self.log(f"\n🎯 [STATS] Successfully filled {success_count}/{len(mapping)} fields")
        return success_count
    
    def click_next(self, driver):
        """Improved next button click with corrected XPath"""
        try:
            # Corrected XPath - close brackets fixed
            next_btns = driver.find_elements(By.XPATH, 
                "//button[contains(translate(., 'NEXT', 'next'), 'next')] | " +
                "//input[@type='submit' and contains(translate(@value, 'NEXT', 'next'), 'next')] | " +
                "//a[contains(translate(., 'NEXT', 'next'), 'next')]"
            )
            
            if next_btns:
                # Scroll to button
                driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", next_btns[0])
                time.sleep(0.5)
                
                # Click using JavaScript for reliability
                driver.execute_script("arguments[0].click();", next_btns[0])
                self.log("➡️ [→] Clicked 'Next' button")
                
                # Wait for next page to load
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.TAG_NAME, "body")))
                time.sleep(1)  # Additional small delay
                return True
            else:
                self.log("⚠️ [!] No next button found")
                return False
        except Exception as e:
            self.log(f"⚠️ [!] Next button click failed: {str(e)} — no worries, retry soon!")
            return False
    
    def fill_next_page(self):
        """Handle filling the next page"""
        if not self.state["driver"] or not self.state["running"]:
            return
        
        driver = self.state["driver"]
        user_data = self.state["user_data"]
        
        self.log(f"\n--- STEP {self.state['step']} ---")
        self.set_status(f"Processing step {self.state['step']}...")
        self.next_btn.config(state=tk.DISABLED)
        
        try:
            web_fields = self.get_form_fields(driver)
            if not web_fields:
                self.log("⚠️ [!] No form fields detected on this page")
                self.next_btn.config(state=tk.NORMAL)
                return
            
            mapping = self.match_fields(web_fields, user_data)
            if not mapping:
                self.log("⚠️ [!] No fields could be matched on this page")
                self.next_btn.config(state=tk.NORMAL)
                return
            
            filled_count = self.fill_form(mapping)
            if filled_count > 0:
                self.state["step"] += 1
            
            if self.auto_next_var.get() and filled_count > 0:
                if self.click_next(driver):
                    self.root.after(1000, self.fill_next_page)  # Recursive call for next page
                else:
                    self.next_btn.config(state=tk.NORMAL)
            else:
                self.next_btn.config(state=tk.NORMAL)
        except Exception as e:
            self.log(f"⚠️ [!] Error processing page: {str(e)}")
            self.next_btn.config(state=tk.NORMAL)
        finally:
            self.set_status("Ready for next action")
    
    def start_automation(self):
        """Start the automation process in a thread"""
        if self.state["running"]:
            return
        
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showerror("Error", "Please enter a valid URL")
            return
        
        file_path = filedialog.askopenfilename(
            title="Select PDF or Excel",
            filetypes=[("PDF Files", "*.pdf"), ("Excel Files", "*.xlsx *.xls")]
        )
        if not file_path:
            return
        
        # Disable UI during operation
        self.next_btn.config(state=tk.DISABLED)
        self.state["running"] = True
        
        # Run in a thread to keep UI responsive
        def automation_thread():
            try:
                self.set_status("Parsing client data...")
                self.log("\n🎉 === Starting Automation ===")
                
                if file_path.endswith(".pdf"):
                    user_data = self.extract_from_pdf(file_path)
                else:
                    user_data = self.extract_from_excel(file_path)
                
                if not user_data:
                    self.log("⚠️ Failed to extract data from file")
                    self.state["running"] = False
                    self.root.after(0, lambda: self.next_btn.config(state=tk.NORMAL))
                    self.set_status("Ready")
                    return
                
                self.log(f"👍 [✓] Data Loaded: {len(user_data)} fields")
                self.state["user_data"] = user_data
                
                self.set_status("Launching browser...")
                driver = self.launch_browser(url)
                if not driver:
                    self.state["running"] = False
                    self.root.after(0, lambda: self.next_btn.config(state=tk.NORMAL))
                    self.set_status("Ready")
                    return
                
                self.state["driver"] = driver
                self.state["step"] = 1
                
                self.set_status("Auto-filling first page...")
                self.root.after(0, self.fill_next_page)
                
            except Exception as e:
                self.log(f"⚠️ Automation error: {str(e)}")
                self.state["running"] = False
                self.root.after(0, lambda: self.next_btn.config(state=tk.NORMAL))
                self.set_status("Error occurred")
        
        threading.Thread(target=automation_thread, daemon=True).start()
    
    def close_app(self):
        """Cleanup before closing"""
        if self.state["running"]:
            if not messagebox.askokcancel("Quit", "Automation is running. Are you sure you want to quit?"):
                return
        
        if self.state["driver"]:
            try:
                self.state["driver"].quit()
            except:
                pass
        
        self.root.destroy()

if __name__ == "__main__":
    root = tk.Tk()
    try:
        app = RPAAutomator(root)
        root.mainloop()
    except Exception as e:
        print(f"Fatal error: {e}")
