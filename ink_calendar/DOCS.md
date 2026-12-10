# INK Calendar

Verjaardags- en evenementenkalender voor het e-ink scherm. Deze add-on draait de
webinterface en de API waar het scherm zijn afbeelding ophaalt.

## Eerste start

1. Start de add-on en open het tabblad **Logboek**. Daar staat één keer het
   gegenereerde wachtwoord: `Generated admin password: …`.
2. Open de webinterface met **Open web UI** of via `http://<home-assistant-ip>:8000`
   en log in als **admin**. Wijzig het wachtwoord onder *Instellingen*.
3. Geef Home Assistant een vast IP-adres in je router, anders vindt het scherm
   de server niet meer.

## Gegevens overnemen van een andere server

1. Kies op de oude server *Instellingen → Back-up → Exporteren*. Je krijgt een JSON-bestand
   met personen, evenementen en instellingen.
2. Kies in deze add-on *Instellingen → Back-up → Terugzetten…* en selecteer dat
   bestand.

Schermen zitten niet in de export. Koppel het scherm opnieuw op de pagina
*Display*: je krijgt een nieuw token. Zet daarna via de seriële console van het
scherm:

```
set server http://<home-assistant-ip>:8000
set id <nummer van het scherm>
set token <het nieuwe token>
run
```

## Zuinig

Chromium, dat de afbeeldingen tekent, draait alleen tijdens het tekenen en stopt
na 60 seconden zonder werk. In rust gebruikt de add-on ongeveer 80 MB geheugen.

## Back-ups

De database zit in de back-ups van Home Assistant. De app maakt daarnaast elke
dag zelf een momentopname (de laatste 30 blijven bewaard).
