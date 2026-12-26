# Ferro e Fango: come funziona
Un episodio ogni 2 giorni alle 18:00, tutto da solo anche a PC spento.
1. **Storia**: la prende da `ferroefango/scaletta.json` (20 già pronte, in ordine). Se manca il testo, lo scrive con i fatti di Wikipedia e lo ricontrolla.
2. **Foto**: solo libere, da Wikimedia Commons. I crediti finiscono nella descrizione.
3. **Voce**: quella clonata. Il campione è cifrato (`ferroefango/voce`), lo apre solo questo GitHub.
4. **Video**: foto in movimento, mappe, cartelli, sottotitoli, musica originale, miniatura.
5. **Uscita**: Zapier legge `feed_leonida.xml` e carica il video su YouTube già programmato.

- **Fermare tutto**: cancella `ferroefango/ACCESO`.
- **Cambiare ritmo o orario**: prime righe di `ferroefango/piano.py`.
- **Aggiungere storie**: `ferroefango/scaletta.json`.
- **Rivedere un episodio**: Release `ff-nome`. Rifarlo: Actions, Ferro e Fango, Run workflow.
- Se rinnovi il token CLAUDE_CODE_OAUTH_TOKEN (dura un anno), la voce va cifrata di nuovo.
