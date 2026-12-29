const translations = {
'title':['Lalaweave — A 3D outfit studio for your Lalafell','Lalaweave — 3D-Atelier für deine Lalafell'],
'nav a[href="#atelier"]':['Screenshots','Einblicke'],
'nav a[href="#guide"]':['Guide','Anleitung'],
'.pill':['Download ↓','Herunterladen ↓'],
'.tag':['<i></i> VERSION 1.0.0   /   BETA 12','<i></i> VERSION 1.0.0   /   BETA 12'],
'.hero h2':['A 3D studio for your Lalafell','Ein 3D-Atelier für deine Lalafell'],
'.hero p':['Give your Lalafell a bigger wardrobe! Tailor outfits from the Long Legs (Bibo+, YAB+, Rue+, Tre+, Neolithe, TBSE…) to size.','Große Auswahl für kleine Beine! Schneidere die Outfits der Langbeine (Bibo+, YAB+, Rue+, Tre+, Neolithe, TBSE…) für deine Lalafell um und fülle ihren Kleiderschrank.'],
'.hero .compat':['For female and male Lalafell using FluxHD2, and for Otopop.','Für weibliche und männliche Lalafell mit FluxHD2 und für Otopop.'],
'.actions .primary':['Download the beta ↓','Beta herunterladen ↓'],
'.actions a:last-child':['Get started →','Erste Schritte →'],
'#guide .label':['QUICK START','SCHNELLSTART'],
'#guide h2':['Your first conversion','Deine erste Konvertierung'],
'#guide p':['Have your game folder and Penumbra mod folder ready. To dress your Lalafell, you’ll need FluxHD2 and at least one compatible source body such as Rue+, YAB+, Tre+, Bibo+, Neolithe, or TBSE for men’s outfits. After installing Neolithe, click Prepare again in Settings.','Halte den Spielordner und deinen Penumbra-Mod-Ordner bereit. Für deine Lalafell brauchst du FluxHD2 und mindestens einen kompatiblen Ausgangskörper wie Rue+, YAB+, Tre+, Bibo+, Neolithe oder TBSE für Männer-Outfits. Klicke nach der Installation von Neolithe in den Einstellungen erneut auf „Vorbereiten“.'],
'li:nth-child(1) div':['<h3>Pick an outfit</h3>On first launch, select the requested folders and click “Prepare”. Choose an outfit made for Hyur women or men. The library lists each PMP in a ZIP separately. You can also drop the ZIP into the window and choose a PMP without extracting it.','<h3>Wähle ein Outfit</h3>Gib beim ersten Start die gewünschten Ordner an und klicke auf „Vorbereiten“. Wähle ein Outfit für weibliche oder männliche Hyuran. Die Bibliothek zeigt jede PMP-Datei im ZIP einzeln an. Du kannst das ZIP auch ins Fenster ziehen und die PMP-Datei ohne Entpacken auswählen.'],
'li:nth-child(2) div':['<h3>Set up the variants</h3>Check the suggested size for each piece. Select the shapes you want from Vanilla, Middy and Shini, then click “Convert”.','<h3>Bereite die Varianten vor</h3>Prüfe die vorgeschlagene Größe für jedes Teil. Wähle unter Vanilla, Middy und Shini die gewünschten Formen aus und klicke auf „Umwandeln“.'],
'li:nth-child(3) div':['<h3>Adjust the fit</h3>Compare the original and the result from the front, the back and the sides. If something bothers you, click the part in the picture, pick a tool in the “Workshop”, set it, wait for the preview to finish, then click “Apply”. “Undo” takes you back at any time.','<h3>Passe den Sitz an</h3>Vergleiche Original und Ergebnis von vorne, von hinten und von der Seite. Stört dich etwas? Klicke im Bild auf das Teil, wähle in der „Werkstatt“ ein Werkzeug, stelle es ein, warte auf die Vorschau und klicke auf „Anwenden“. Mit „Rückgängig“ kommst du jederzeit zurück.'],
'li:nth-child(4) div':['<h3>Export your PMP</h3>Click “Export PMP” and import the new file into Penumbra. With FluxHD2, choose the same shape as the body. Check how the outfit moves in game.','<h3>Exportiere deine PMP-Datei</h3>Klicke auf „PMP exportieren“ und importiere die neue Datei in Penumbra. Wähle bei FluxHD2 dieselbe Form wie beim Körper. Prüfe im Spiel, wie das Outfit in Bewegung aussieht.'],
'#telecharger h2':['Install Lalaweave · Beta 13','Lalaweave Beta 13 installieren'],
'#telecharger .compat':['This beta is for female and male Lalafell using FluxHD2, and for Otopop.','Diese Beta ist für weibliche und männliche Lalafell mit FluxHD2 und für Otopop.'],
'#telecharger > p + p':['Choose the file for your system.','Wähle die passende Datei für dein System.'],
'article:first-child p':['Download and run <code>Lalaweave.exe</code>.','Lade <code>Lalaweave.exe</code> herunter und starte die Datei.'],
'article:last-child p':['Make the AppImage executable or install the Flatpak. You only need one of the two.','Mache das AppImage ausführbar oder installiere das Flatpak. Du brauchst nur eines der beiden Formate.'],
'#telecharger .primary':['Release notes and SHA-256 ↗','Versionshinweise und SHA-256 ↗'],
'#faq .label':['FREQUENTLY ASKED QUESTIONS','HÄUFIGE FRAGEN'],
'#faq h2':['Need help?','Brauchst du Hilfe?'],
'footer small':['Independent project · MIT licence','Unabhängiges Projekt · MIT-Lizenz'],
'footer a:last-child':['Back to top ↑','Nach oben ↑'],
'#close':['Close ×','Schließen ×']
}
const faq=[
['Which characters can I convert outfits for?','Für welche Charaktere kann ich Outfits konvertieren?'],
['Lalaweave converts Hyur outfits, for women or for men (TBSE), to FluxHD2 or Otopop, and Otopop outfits to FluxHD2.','Lalaweave passt Outfits für weibliche oder männliche Hyuran (TBSE) an FluxHD2 oder Otopop an und Otopop-Outfits an FluxHD2.'],
['What about male Lalafell?','Und männliche Lalafell?'],
['Yes, with FluxHD2. A TBSE outfit can go to a male or a female Lalafell, and an outfit for women can go to a man too. This is new, and less tried than the rest.','Ja, mit FluxHD2. Ein TBSE-Outfit kann an männliche oder weibliche Lalafell gehen, und ein Outfit für Frauen auch an einen Mann. Das ist neu und weniger erprobt als der Rest.'],
['Do I need a GitHub account to download Lalaweave?','Brauche ich ein GitHub-Konto, um Lalaweave herunterzuladen?'],
['No. The repository and downloads are public. You can download the beta without signing in.','Nein. Das Repository und die Downloads sind öffentlich. Du kannst die Beta ohne Anmeldung herunterladen.'],
['Does conversion change the original file?','Ändert die Konvertierung die Originaldatei?'],
['Conversion creates a new PMP. Projects store your adjustments and the path to the source file. Keep it in place so you can reopen your project.','Bei der Konvertierung entsteht eine neue PMP-Datei. Projekte speichern deine Anpassungen und den Pfad zur Quelldatei. Lass sie am selben Ort, damit du dein Projekt wieder öffnen kannst.'],
['Do visibility settings affect the exported file?','Wirken sich die Sichtbarkeitseinstellungen auf den Export aus?'],
['The checkboxes control the preview. You can choose the pieces again in Penumbra. A greyed-out box means the selected variant doesn’t include that piece.','Die Kästchen steuern die Vorschau. In Penumbra kannst du die Teile erneut auswählen. Ein ausgegrautes Kästchen bedeutet, dass das Teil in der gewählten Variante fehlt.'],
['Which languages are available?','Welche Sprachen stehen zur Verfügung?'],
['Lalaweave uses your system language if it’s English, French or German. Otherwise it defaults to English. You can switch languages for the session in the library.','Lalaweave übernimmt die Systemsprache, wenn sie Deutsch, Französisch oder Englisch ist. Sonst startet es auf Englisch. In der Bibliothek kannst du die Sprache für die laufende Sitzung ändern.'],
['How do I install the beta on Linux?','Wie installiere ich die Beta unter Linux?'],
['Open a terminal in your downloads folder. For the AppImage, run','Öffne ein Terminal im Download-Ordner. Für das AppImage verwende folgende Befehle'],
['Or use Flatpak','Alternativ mit Flatpak']
]
const galleries={
en:[
['3D comparison','A dress from the game before and after conversion','Original on the left, conversion on the right. Rotate both views together or uncheck “Compare” to enlarge the result.'],
['Textures','Outfit preview with textures','Turn on “Textures” to see the available materials. Dyes and some effects may look different in game.'],
['Workshop','A selected part and the tools of the workshop','Click a part in the picture or in the list. The 28 tools are sorted in four groups, with a search box.'],
['Setup','Size and shape selection','Choose a size for each piece and select the shapes to include in your export.']],
de:[
['3D-Vergleich','Ein Kleid aus dem Spiel vor und nach der Konvertierung','Links siehst du das Original, rechts die Konvertierung. Drehe beide Ansichten zusammen oder deaktiviere „Vergleichen“, um das Ergebnis zu vergrößern.'],
['Texturen','Outfit mit Texturen','Aktiviere „Texturen“, um die verfügbaren Materialien zu sehen. Färbungen und manche Effekte können im Spiel anders aussehen.'],
['Werkstatt','Ein ausgewähltes Teil und die Werkzeuge der Werkstatt','Klicke im Bild oder in der Liste auf ein Teil. Die 28 Werkzeuge sind in vier Gruppen sortiert, dazu gibt es ein Suchfeld.'],
['Vorbereitung','Größen und Körperformen auswählen','Wähle für jedes Teil eine Größe und lege fest, welche Formen du exportieren möchtest.']]
}
