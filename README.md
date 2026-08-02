# 🚀 Supercharged Multi-Model AI Agent Platform 🤖

Yeh ek **Ultra-Powerful, Legitimate, Production-Ready Multi-Model AI Agent Platform** hai jismein dynamic tool execution (Live Web Search & Math Calculation), SSE-based streaming response, and full thread context management directly SQLite database me available hai.

Aap isme **OpenAI (GPT-4o/GPT-4o-mini)**, **Anthropic (Claude 3.5 Sonnet)**, **Google Gemini**, **OpenRouter**, ya fir **Local Ollama (Llama 3, Mistral)** models directly toggle karke execute kar sakte hain.

---

## 🔥 Key Features

1. **Dual System Tools (Live plugins)**:
   - **Live Web Search**: DuckDuckGo API search integration ke sath AI automatic live web queries run kar sakta hai up-to-date details nikalne ke liye.
   - **Math Solver**: Trigonometric, algebraic aur multiple dynamic expressions ko safe mode me run and calculate kar sakta hai.
2. **Smooth Streaming (Server Sent Events)**: Real-time response load, stream formatting, loading state, streaming blinks, copy-to-clipboard blocks aur dynamic tools feedback.
3. **Robust Database Storage**: Complete SQLite database (`SQLAlchemy` model layer mapping) jo threads state, messages hierarchy, and user input variables permanently save karti hai.
4. **Clean Modern Design**: Fully responsive Tailwind UI sidebar container model control, live files upload parser support, and adaptive mobile responsive layouts.

---

## 📂 Project Directory Structure

```bash
├── main.py              # FastAPI Server entry point, REST API routers & streaming endpoints
├── agent.py             # Core unified provider client engine with multi-loop Tool-calling reasoning
├── tools.py             # Live Tools engine (Web Search & Safe Math compiler wrapper)
├── database.py          # SQLAlchemy SQLite connection pooling & storage schemas
├── static/              # Modern UI Static Folder assets
│   ├── index.html       # Dynamic responsive chat screen interface
│   ├── app.js           # Production streaming handler client, markdown rendering, thread managers
│   └── style.css        # Interactive custom scrollbars and dark elements styling
├── .env.example         # System configuration credentials template file
├── requirements.txt     # Python libraries stack mapping
├── Dockerfile           # Robust container configurations
└── README.md            # Comprehensive Setup Guide (This file)
```

---

## 🛠️ Local Installation & Setup Guide

Sare instructions local/developer machine par project setup karne ke liye:

### Step 1: Clone or Copy repository
Make sure you have all files extracted or written in your workspace.

### Step 2: Virtual Environment Setup
```bash
python3 -m venv venv
source venv/bin/activate  # Windows user: venv\Scripts\activate
```

### Step 3: Install Required Dependencies
```bash
pip install -r requirements.txt
```

### Step 4: Environment Variables configuration
`.env.example` file ko copy karein aur `.env` name se save karein:
```bash
cp .env.example .env
```
Isme apne valid Provider Keys fill karein (E.g. `OPENAI_API_KEY` or `OPENROUTER_API_KEY` etc).

### Step 5: Start Local FastAPI Server
```bash
uvicorn main:app --reload --port 8000
```
Server live hone ke baad search URL: **`http://localhost:8000`** directly system browser me open karein!

---

## 🐳 Running via Docker

Agar aap single command with standard configurations execute karna chahte hain:

```bash
# Build the Docker image
docker build -t ai-agent-studio .

# Run the container with your secrets
docker run -d -p 8000:8000 --env-file .env --name ai-agent-instance ai-agent-studio
```

---

## 🌍 Complete Production Deployment Guide on VPS (Ubuntu Linux)

Apne private production server (DigitalOcean, AWS EC2, Linode, Hostinger VPS) par launch karne ke step-by-step complete system setup details:

### A. Server Setup & System Prep
SSH login karne ke baad server update karke dynamic packages configure karein:
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3-pip python3-venv git nginx sqlite3
```

Clone your files directory to `/var/www/ai-agent-studio`:
```bash
sudo mkdir -p /var/www/ai-agent-studio
# Copy all files here, then navigate to target
cd /var/www/ai-agent-studio
```

Create virtual environment:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### B. Systemd Daemon setup (Background Service)
Taki system restart ya terminal close hone par aapka API background me chalta rahe, create a service file:
```bash
sudo nano /etc/systemd/system/ai-agent.service
```

Add the following configurations:
```ini
[Unit]
Description=FastAPI AI Agent Platform Service
After=network.target

[Service]
User=root
WorkingDirectory=/var/www/ai-agent-studio
ExecStart=/var/www/ai-agent-studio/venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000 --workers 4
Restart=always
EnvironmentFile=/var/www/ai-agent-studio/.env

[Install]
WantedBy=multi-user.target
```

Enable and start your service daemon:
```bash
sudo systemctl daemon-reload
sudo systemctl start ai-agent
sudo systemctl enable ai-agent
```
Verify state with `sudo systemctl status ai-agent`.

### C. Nginx Reverse Proxy with Free SSL Setup (Let's Encrypt)
Configure Nginx to route public web traffic securely:
```bash
sudo nano /etc/nginx/sites-available/ai-agent
```

Append configuration:
```nginx
server {
    listen 80;
    server_name your-domain-or-ip.com;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Support Server-Sent Events (SSE) streaming connections
        proxy_http_version 1.1;
        proxy_set_header Connection '';
        proxy_buffering off;
        proxy_cache off;
        chunked_transfer_encoding on;
        read_timeout 600s;
    }
}
```

Enable virtual host and restart:
```bash
sudo ln -s /etc/nginx/sites-available/ai-agent /etc/nginx/sites-enabled/
sudo rm /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl restart nginx
```

#### Install SSL (Securing your domain with HTTPS):
```bash
sudo apt install -y certbot python3-certbot-nginx
sudo certbot --nginx -d your-domain-or-ip.com
```

🎉 Ab aapka secure platform complete production deployment ke sath safely accessible hai!
