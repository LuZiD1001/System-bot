# 🛡️ WakeSettings — System Bot

> Dein All-in-One Schutz- und Utility-Bot für den WakeSettings Discord Server.

---

## ✨ Features

### 🤖 AutoMod (Automatische Moderation)
| Feature | Beschreibung |
|---|---|
| 🤬 Schimpfwort-Filter | Konfigurierbare Wortliste — löscht Nachrichten & verwarn automatisch |
| 💬 Anti-Spam | Blockiert Nachrichten-Spam (X Msgs in Y Sekunden) |
| 📢 Anti-Mention-Spam | Blockiert Massen-Pings |
| 🔗 Anti-Invite | Discord-Invite-Links automatisch löschen |
| 🔠 Anti-Caps | Blockiert Nachrichten mit zu vielen Großbuchstaben |
| 🚨 Raid-Schutz | Alarm bei vielen Joins in kurzer Zeit |
| 📋 Edit-Log | Bearbeitete Nachrichten loggen |
| 🗑️ Delete-Log | Gelöschte Nachrichten loggen |
| ⚠️ Auto-Stufen | Warn → Mute (10 Min) → Mute (1h) → Ban |

### 🛡️ Moderation
| Befehl | Beschreibung |
|---|---|
| `/warn` | User verwarnen |
| `/warns` | Verwarnungen eines Users anzeigen |
| `/clearwarns` | Verwarnungen löschen |
| `/mute` | User für X Minuten muten |
| `/unmute` | User entmuten |
| `/kick` | User kicken |
| `/ban` | User bannen |
| `/unban` | User per ID entbannen |
| `/purge` | Bis zu 100 Nachrichten löschen |
| `/slowmode` | Slowmode setzen/deaktivieren |
| `/lockdown` | Channel für normale User sperren |
| `/unlock` | Channel entsperren |
| `/userinfo` | Detaillierte User-Infos anzeigen |
| `/serverinfo` | Server-Statistiken anzeigen |

### 🔧 Utility
| Befehl | Beschreibung |
|---|---|
| `/ping` | Bot-Latenz anzeigen |
| `/uptime` | Wie lange der Bot läuft |
| `/avatar` | Avatar eines Users anzeigen (mit Download-Links) |
| `/banner` | Banner eines Users anzeigen |
| `/roleinfo` | Infos und Berechtigungen einer Rolle |
| `/poll` | Abstimmung mit bis zu 4 Optionen erstellen |
| `/say` | Bot sendet eine Nachricht (Admin) |
| `/embed` | Custom Embed senden (Admin) |
| `/announce` | Ankündigung mit optionalem Ping (Admin) |
| `/remind` | Erinnerung setzen (Ping per DM) |
| `/coinflip` | Münzwurf |
| `/roll` | Würfeln (z.B. `/roll 2d6`) |
| `/8ball` | Magic 8-Ball Antworten |
| `/math` | Mathematische Ausdrücke berechnen |

### ⚙️ AutoMod-Konfiguration
| Befehl | Beschreibung |
|---|---|
| `/automod status` | Alle Einstellungen anzeigen |
| `/automod toggle <feature>` | Feature an/ausschalten |
| `/automod addword <wort>` | Wort zur Blacklist hinzufügen |
| `/automod removeword <wort>` | Wort von der Blacklist entfernen |
| `/automod wordlist` | Alle gesperrten Wörter anzeigen |
| `/automod spamconfig` | Spam-Schwellenwert anpassen |
| `/automod exemptchannel` | Channel vom AutoMod ausnehmen |

---

## 🚀 Setup

### 1. Bot erstellen
1. Gehe zu [discord.dev/applications](https://discord.com/developers/applications)
2. Neue Application → Bot erstellen
3. Token kopieren
4. **Privileged Intents** aktivieren: `Server Members Intent` + `Message Content Intent`

### 2. Berechtigungen
Der Bot benötigt folgende Berechtigungen:
- `Manage Messages` — AutoMod & Purge
- `Manage Channels` — Lockdown & Slowmode
- `Kick Members` — /kick
- `Ban Members` — /ban
- `Manage Roles` — Muted-Rolle vergeben
- `Moderate Members` — Discord Timeout (Fallback für Mute)
- `Read Messages / View Channels`
- `Send Messages`
- `Embed Links`
- `Attach Files`
- `Read Message History`

### 3. .env konfigurieren
```bash
cp .env.example .env
# .env mit deinen IDs befüllen
```

### 4. Muted-Rolle (optional aber empfohlen)
1. Erstelle eine Rolle `Muted`
2. Entferne `Send Messages` in allen Channels oder Kategorie-Ebene
3. ID in `.env` als `MUTED_ROLE_ID` eintragen
4. Wenn nicht konfiguriert, nutzt der Bot automatisch Discord's eigenes Timeout-System

### 5. Starten
```bash
pip install -r requirements.txt
python bot.py
```

### Railway/Heroku Deployment
Einfach das Repo pushen — `Procfile` und `nixpacks.toml` sind bereits vorhanden.

---

## 📁 Dateistruktur
```
wakesettings-system-bot/
├── bot.py                  # Hauptdatei
├── cogs/
│   ├── automod.py          # AutoMod + Logging
│   ├── moderation.py       # Moderations-Commands
│   └── utility.py          # Fun & Utility Commands
├── data/
│   └── automod.json        # Warns, Konfiguration (auto-generiert)
├── .env.example            # Konfig-Vorlage
├── requirements.txt
├── Procfile
└── nixpacks.toml
```

---

## 🔗 Links
- **Discord:** [.gg/wakesettings](https://discord.gg/wakesettings)
- **Ticket Bot:** wakesettings-v2
- **Verify Bot:** wakesettings-verify-bot
