import os

# This uses the 'openssl' command line. 
# If you are on Windows, ensure OpenSSL is installed or use Git Bash.
def generate_certs():
    print("Generating self-signed SSL certificates...")
    os.system('openssl req -x509 -newkey rsa:4096 -nodes -out server.crt -keyout server.key -days 365 -subj "/C=IN/ST=Karnataka/L=Bangalore/O=BTechProject/CN=localhost"')
    print("Done! You should now see 'server.crt' and 'server.key' in your folder.")

if __name__ == "__main__":
    generate_certs()