# Cloudflare Tunnel Setup Guide (Ollama + Oshitech AI)

Ollama ko directly Cloudflare edge pe host nahi kiya ja sakta, lekin **Cloudflare Tunnel (`cloudflared`)** se aap apne PC / local server / VPS pe chal rahe **free Ollama + `oshitech-ai`** ko free HTTPS URL (`https://ai.oshitech.in`) pe secure expose kar sakte ho — bina router port forwarding ke!

## Step 1: Ollama Install & Model Pull (100% Free)
```powershell
# Ollama install karne ke baad:
ollama pull qwen2.5:3b
# (Chhote PC/laptop ke liye: qwen2.5:3b  |  16GB+ RAM ke liye: qwen2.5:7b)
ollama list
```

## Step 2: `oshitech-ai` Start Karo (Without Docker)
```powershell
cd e:\Oshitech-Erp-Solution-main\oshitech-ai
copy .env.example .env
# .env mein AI_SERVICE_API_KEY set karo!
# ERP default order: Django PRIMARY (127.0.0.1:8000) -> FastAPI fallback (127.0.0.1:8001)
powershell -ExecutionPolicy Bypass -File .\start-ai.ps1
```

## Step 3: Cloudflare Tunnel Install & Connect
```powershell
# Windows (winget)
winget install --id Cloudflare.cloudflared

# Login to your Cloudflare account
cloudflared tunnel login

# Ek naya tunnel banao
cloudflared tunnel create oshitech-ai

# DNS route add karo (oshitech.in domain Cloudflare par hona chahiye)
cloudflared tunnel route dns oshitech-ai ai.oshitech.in
```

`cloudflare/tunnel-config.example.yml` ko `~/.cloudflared/config.yml` mein copy karo, `YOUR_TUNNEL_UUID` update karo, aur run karo:
```powershell
powershell -ExecutionPolicy Bypass -File .\start-tunnel.ps1 -TunnelName oshitech-ai
```

Ab **`https://ai.oshitech.in/health`** live hoga!

## Step 4: Optional 24/7 Cloud Fallback (Cloudflare Workers AI)
Agar aapka PC band ho to AI chalta rahe, iske liye `.env` mein ye 2 values set kar do:
1. Cloudflare Dashboard → **AI → Workers AI** → **Use REST API** → API Token banao.
2. `.env` mein fill karo:
   ```env
   CLOUDFLARE_ACCOUNT_ID=your-account-id
   CLOUDFLARE_API_TOKEN=your-workers-ai-token
   CLOUDFLARE_AI_MODEL=@cf/meta/llama-3.1-8b-instruct
   ```
Service automatically **pehle Ollama** try karegi; agar Ollama off/unreachable hua to **automatically Cloudflare Workers AI** pe switch kar degi!

## Security Checklist
- Production mein `AI_ENV=production` aur strong `AI_SERVICE_API_KEY` zaroor set rakho.
- Raw port `11434` (Ollama) ko internet pe publicly mat kholna — sirf `oshitech-ai` (`:8200`) ko expose karo.
- `AI_MASK_PII=true` hamesha ON rakho taaki Aadhaar, phone, email, OTP, aur password redact ho jaayein.
