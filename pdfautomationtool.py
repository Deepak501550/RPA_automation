import tkinter as tk
from tkinter import ttk, messagebox
from selenium import webdriver
from selenium.webdriver.common.by import By

# Launch Chrome with remote debugging: chrome.exe --remote-debugging-port=9222 --user-data-dir="C:\chrome-debug"

# Connect to existing Chrome
def connect_to_chrome():
    options = webdriver.ChromeOptions()
    options.add_experimental_option("debuggerAddress", "127.0.0.1:9222")
    driver = webdriver.Chrome(options=options)
    return driver

class SmartFormFiller:
    def __init__(self, root):
        self.root = root
        self.root.title("Smart Web Form Filler")
        self.driver = None
        self.fields = []
        self.field_vars = []

        self.create_widgets()

    def create_widgets(self):
        ttk.Label(self.root, text="Smart Form Mapper", font=('Helvetica', 16)).pack(pady=10)

        self.connect_btn = ttk.Button(self.root, text="Connect to Chrome", command=self.connect_browser)
        self.connect_btn.pack(pady=5)

        self.scan_btn = ttk.Button(self.root, text="Scan Input Fields", command=self.scan_fields, state='disabled')
        self.scan_btn.pack(pady=5)

        self.mapping_frame = ttk.Frame(self.root)
        self.mapping_frame.pack(fill='both', expand=True)

        self.fill_btn = ttk.Button(self.root, text="Fill & Submit", command=self.fill_form, state='disabled')
        self.fill_btn.pack(pady=10)

    def connect_browser(self):
        try:
            self.driver = connect_to_chrome()
            messagebox.showinfo("Success", "Connected to browser!")
            self.scan_btn['state'] = 'normal'
        except Exception as e:
            messagebox.showerror("Error", f"Could not connect: {e}")

    def scan_fields(self):
        try:
            self.fields = self.driver.find_elements(By.XPATH, "//input[not(@type='hidden')]")
            for widget in self.mapping_frame.winfo_children():
                widget.destroy()

            self.field_vars.clear()

            for idx, field in enumerate(self.fields):
                label = field.get_attribute("name") or field.get_attribute("id") or field.get_attribute("placeholder") or f"Field {idx+1}"
                ttk.Label(self.mapping_frame, text=label).grid(row=idx, column=0, padx=5, pady=5, sticky="e")
                var = tk.StringVar()
                entry = ttk.Entry(self.mapping_frame, textvariable=var, width=40)
                entry.grid(row=idx, column=1, padx=5, pady=5)
                self.field_vars.append(var)

            self.fill_btn['state'] = 'normal'
        except Exception as e:
            messagebox.showerror("Error", f"Scan failed: {e}")

    def fill_form(self):
        try:
            for field, var in zip(self.fields, self.field_vars):
                field.clear()
                field.send_keys(var.get())

            # Try to click "Next" or "Submit" button
            try:
                button = self.driver.find_element(By.XPATH, "//button[contains(text(), 'Next') or contains(text(), 'Submit')]")
                button.click()
            except:
                pass

            messagebox.showinfo("Success", "Form filled and submitted!")
        except Exception as e:
            messagebox.showerror("Error", f"Filling failed: {e}")

if __name__ == "__main__":
    root = tk.Tk()
    app = SmartFormFiller(root)
    root.mainloop()
