' SmartDesk — démarrage automatique à l'ouverture de session Windows.
' 1. Stack Docker dans WSL (conteneurs en restart: unless-stopped)
' 2. Chien de garde public : il lance et surveille le superviseur du tunnel
'    Cloudflare (serve-public.sh), qui maintient l'URL dans .run/tunnel.url.
Set ws = CreateObject("Wscript.Shell")
ws.CurrentDirectory = "C:\Users\user\Desktop\futur1"
ws.Run "wsl.exe -d Ubuntu -- bash -c ""cd /mnt/c/Users/user/Desktop/futur1 && docker compose -f docker-compose.yml -f docker-compose.prebuilt.yml up -d""", 0, False
WScript.Sleep 20000
ws.Run """C:\Program Files\Git\bin\bash.exe"" -c ""bash scripts/watchdog-public.sh >> .run/watchdog-task.log 2>&1""", 0, False