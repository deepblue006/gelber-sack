"""Schickt die Gelber-Sack-Erinnerung als Push-Mitteilung aufs iPhone.

Läuft bei GitHub (siehe .github/workflows/erinnerung.yml). GitHub startet es viermal am Abend
(UTC-Zeiten); hier wird ausgerechnet, welcher Lauf in Konstanz gerade 17 bzw. 19 Uhr ist,
damit Sommer- und Winterzeit stimmen. Gesendet wird nur, wenn morgen der gelbe Sack kommt.

Geheimnisse (GitHub → Settings → Secrets and variables → Actions):
  VAPID_PRIVATE_KEY  der geheime Schlüssel (ganzer Text inkl. BEGIN/END-Zeilen)
  PUSH_ABO           der Code aus der App (ein Gerät) oder eine Liste solcher Codes
"""
import datetime as dt
import json
import os
import sys
import tempfile
from zoneinfo import ZoneInfo

from pywebpush import WebPushException, webpush

BERLIN = ZoneInfo("Europe/Berlin")
ABSENDER = "https://deepblue006.github.io/gelber-sack/"
TAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August",
          "September", "Oktober", "November", "Dezember"]


def abholtage():
    with open("termine.json", encoding="utf-8") as f:
        return {dt.date.fromisoformat(s) for s in json.load(f)["abholung"]}


def empfaenger():
    roh = os.environ.get("PUSH_ABO", "").strip()
    if not roh:
        sys.exit("Fehler: Das Geheimnis PUSH_ABO fehlt. Code aus der App bei GitHub eintragen.")
    daten = json.loads(roh)
    return daten if isinstance(daten, list) else [daten]


def senden(titel, text):
    pem = os.environ.get("VAPID_PRIVATE_KEY", "").strip()
    if not pem:
        sys.exit("Fehler: Das Geheimnis VAPID_PRIVATE_KEY fehlt.")
    with tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False) as f:
        f.write(pem + "\n")
        schluessel = f.name
    fehler = 0
    for abo in empfaenger():
        try:
            webpush(
                subscription_info=abo,
                data=json.dumps({"titel": titel, "text": text}, ensure_ascii=False),
                vapid_private_key=schluessel,
                vapid_claims={"sub": ABSENDER},
                ttl=6 * 3600,
                headers={"Urgency": "high"},
            )
            print("Gesendet an", abo.get("endpoint", "?")[:45] + "…")
        except WebPushException as e:
            fehler += 1
            antwort = e.response.text if e.response is not None else ""
            print("Senden fehlgeschlagen:", e, antwort)
            if e.response is not None and e.response.status_code in (404, 410):
                print("→ Dieses Gerät ist nicht mehr angemeldet. In der App Mitteilungen neu einschalten "
                      "und den neuen Code als PUSH_ABO eintragen.")
    os.unlink(schluessel)
    if fehler:
        sys.exit(1)


def main():
    if os.environ.get("TEST") == "true":
        senden("🟡 Test: Gelbe Säcke runterbringen!",
               "Wenn du das siehst, klappt die Erinnerung. Tippen öffnet das große Bild.")
        return

    zeitplan = os.environ.get("ZEITPLAN", "").split()
    if len(zeitplan) < 2:
        print("Kein Zeitplan-Lauf – nichts zu tun.")
        return
    jetzt = dt.datetime.now(dt.timezone.utc)
    geplant = jetzt.replace(hour=int(zeitplan[1]), minute=int(zeitplan[0]), second=0, microsecond=0)
    if geplant > jetzt:  # Lauf hat sich über Mitternacht (UTC) verspätet
        geplant -= dt.timedelta(days=1)
    ortszeit = geplant.astimezone(BERLIN)
    if ortszeit.hour not in (17, 19):
        print(f"Dieser Lauf wäre {ortszeit:%H:%M} Uhr in Konstanz – gehört zur anderen Jahreszeit, nichts zu tun.")
        return

    morgen = ortszeit.date() + dt.timedelta(days=1)
    if morgen not in abholtage():
        print(f"{ortszeit:%d.%m.%Y %H:%M}: morgen ({morgen:%d.%m.}) keine Abholung – nichts zu tun.")
        return

    wann = f"{TAGE[morgen.weekday()]}, {morgen.day}. {MONATE[morgen.month - 1]}"
    if ortszeit.hour == 17:
        senden("🟡 Gelbe Säcke runterbringen!",
               f"Morgen früh ({wann}) wird der gelbe Sack abgeholt. Tippen für das Bild.")
    else:
        senden("🟡 Nochmal: Gelbe Säcke!",
               f"Stehen sie schon unten? Morgen früh ({wann}) wird abgeholt.")


if __name__ == "__main__":
    main()
