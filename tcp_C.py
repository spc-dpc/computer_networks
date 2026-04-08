import socket
import ssl
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import threading
import os

SERVER_IP = "10.254.2.27"
PORT = 5000
BUFFER = 65536

selected_files = []


def log(msg):
    text_box.insert(tk.END, msg + "\n")
    text_box.see(tk.END)


def choose_file():
    global selected_files
    selected_files = filedialog.askopenfilenames()

    for f in selected_files:
        log("📂 Selected: " + f)


def upload_file():
    if not selected_files:
        messagebox.showerror("Error", "Select files first")
        return

    for f in selected_files:
        threading.Thread(target=upload_process, args=(f,)).start()


def upload_process(file_path):
    try:
        fmt = format_var.get()

        context = ssl._create_unverified_context()
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        client = context.wrap_socket(sock, server_hostname="localhost")

        log("🔗 Connecting to server...")
        client.connect((SERVER_IP, PORT))

        filename = os.path.basename(file_path)

        client.send((filename + "|" + fmt).encode())

        with open(file_path, "rb") as f:
            data = f.read()

        client.send(str(len(data)).encode().ljust(16))
        client.sendall(data)

        log(f"📤 Uploading: {filename}")

        response = client.recv(1024)

        if response == b"ERROR":
            log(f"{filename} ❌ Unsupported format")
            messagebox.showerror("Error", f"{filename} cannot be converted")
            return

        server_filename = response.decode().strip()

        log("⚙️ Converting...")

        size = int(client.recv(16).decode().strip())

        received = b''
        while len(received) < size:
            chunk = client.recv(BUFFER)
            if not chunk:
                break
            received += chunk

        with open(server_filename, "wb") as f:
            f.write(received)

        log(f"✅ Done → {server_filename}")

        messagebox.showinfo("Success", f"Saved as {server_filename}")

        client.close()

    except Exception as e:
        messagebox.showerror("Error", str(e))


# ================= GUI =================

root = tk.Tk()
root.title("🔐 Secure File Converter")
root.geometry("600x550")
root.configure(bg="#1e1e2f")

# Title
tk.Label(
    root,
    text="Secure File Converter",
    font=("Arial", 18, "bold"),
    bg="#1e1e2f",
    fg="#00ffcc"
).pack(pady=10)

# Select Button
tk.Button(
    root,
    text="📂 Select Files",
    bg="#4CAF50",
    fg="white",
    width=20,
    command=choose_file
).pack(pady=10)

# Format Dropdown
format_var = tk.StringVar()
format_menu = ttk.Combobox(root, textvariable=format_var, width=25)
format_menu["values"] = ("pdf", "docx", "txt", "jpg", "png", "csv", "bin")
format_menu.current(0)
format_menu.pack(pady=10)

# Upload Button
tk.Button(
    root,
    text="🚀 Upload & Convert",
    bg="#2196F3",
    fg="white",
    width=20,
    command=upload_file
).pack(pady=10)

# Log Box
text_box = tk.Text(
    root,
    height=18,
    width=70,
    bg="#0f172a",
    fg="#22c55e",
    font=("Consolas", 10)
)
text_box.pack(pady=10)

root.mainloop()