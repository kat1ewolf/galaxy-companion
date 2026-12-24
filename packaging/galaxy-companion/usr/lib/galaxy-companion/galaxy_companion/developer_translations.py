# SPDX-License-Identifier: MIT
"""Developer settings and adb prompt catalogue: (es, fr, de, it, pt).

Worded after Android's own Developer options where it has the same string.
"""

TRANSLATIONS = {
    "Developer": ("Desarrollador", "Développeur", "Entwickler", "Sviluppatore", "Programador"),
    "Debugging": ("Depuración", "Débogage", "Debugging", "Debug", "Depuração"),
    "A computer with adb can open a shell, copy files and install software as you. "
    "Each computer has to be allowed on this screen first.": (
        "Un ordenador con adb puede abrir una shell, copiar archivos e instalar software en "
        "tu nombre. Cada ordenador debe permitirse primero en esta pantalla.",
        "Un ordinateur avec adb peut ouvrir un shell, copier des fichiers et installer des "
        "logiciels en votre nom. Chaque ordinateur doit d’abord être autorisé sur cet écran.",
        "Ein Computer mit adb kann in deinem Namen eine Shell öffnen, Dateien kopieren und "
        "Software installieren. Jeder Computer muss zuerst auf diesem Bildschirm erlaubt werden.",
        "Un computer con adb può aprire una shell, copiare file e installare software a tuo "
        "nome. Ogni computer deve prima essere consentito su questo schermo.",
        "Um computador com adb pode abrir uma shell, copiar ficheiros e instalar software em "
        "seu nome. Cada computador tem de ser permitido primeiro neste ecrã."),
    "USB debugging": ("Depuración por USB", "Débogage USB", "USB-Debugging", "Debug USB", "Depuração USB"),
    "Debug mode when USB is connected": (
        "Modo de depuración cuando el USB esté conectado",
        "Mode débogage lorsqu’un câble USB est connecté",
        "Debug-Modus bei Anschluss über USB",
        "Modalità debug quando è connesso USB",
        "Modo de depuração quando o USB está ligado"),
    "Revoke USB debugging authorisations": (
        "Revocar autorizaciones de depuración por USB",
        "Révoquer les autorisations de débogage USB",
        "USB-Debugging-Autorisierungen aufheben",
        "Revoca autorizzazioni debug USB",
        "Revogar autorizações de depuração USB"),
    "Wireless debugging": ("Depuración inalámbrica", "Débogage sans fil", "Kabelloses Debugging",
                           "Debug wireless", "Depuração sem fios"),
    "Debug mode when Wi-Fi is connected": (
        "Modo de depuración cuando el Wi-Fi esté conectado",
        "Mode débogage lorsque le Wi-Fi est connecté",
        "Debug-Modus bei aktiver WLAN-Verbindung",
        "Modalità debug quando è connesso il Wi-Fi",
        "Modo de depuração quando o Wi-Fi está ligado"),
    "IP address & port": ("Dirección IP y puerto", "Adresse IP et port", "IP-Adresse und Port",
                          "Indirizzo IP e porta", "Endereço IP e porta"),
    "adb daemon": ("Servicio adb", "Service adb", "adb-Dienst", "Servizio adb", "Serviço adb"),
    "{count} computers always allowed": (
        "{count} ordenadores siempre permitidos", "{count} ordinateurs toujours autorisés",
        "{count} Computer immer erlaubt", "{count} computer sempre consentiti",
        "{count} computadores sempre permitidos"),
    "1 computer always allowed": (
        "1 ordenador siempre permitido", "1 ordinateur toujours autorisé", "1 Computer immer erlaubt",
        "1 computer sempre consentito", "1 computador sempre permitido"),
    "No computer is always allowed": (
        "Ningún ordenador está siempre permitido", "Aucun ordinateur n’est toujours autorisé",
        "Kein Computer ist immer erlaubt", "Nessun computer è sempre consentito",
        "Nenhum computador está sempre permitido"),
    "Not connected": ("Sin conexión", "Non connecté", "Nicht verbunden", "Non connesso", "Sem ligação"),
    "Off": ("Desactivado", "Désactivé", "Aus", "Disattivato", "Desativado"),
    "Running": ("En ejecución", "En cours d’exécution", "Läuft", "In esecuzione", "Em execução"),
    "Not running": ("Detenido", "Arrêté", "Läuft nicht", "Non in esecuzione", "Parado"),
    "Allow USB debugging?": ("¿Permitir depuración por USB?", "Autoriser le débogage USB ?",
                             "USB-Debugging zulassen?", "Consentire debug USB?",
                             "Permitir depuração USB?"),
    "USB debugging is intended for development purposes only. Use it to copy data between "
    "your computer and your device, install apps on your device without notification, and "
    "read log data.": (
        "La depuración por USB solo está indicada para actividades de desarrollo. Puedes "
        "utilizarla para intercambiar datos entre el ordenador y el dispositivo, para instalar "
        "aplicaciones en el dispositivo sin recibir notificaciones y para leer datos de registro.",
        "Le débogage USB est conçu uniquement pour le développement. Utilisez-le pour copier "
        "des données entre votre ordinateur et votre appareil, installer des applications sur "
        "votre appareil sans notification et lire les données de journal.",
        "USB-Debugging ist nur für Entwicklungszwecke vorgesehen. Damit kannst du Daten "
        "zwischen deinem Computer und deinem Gerät kopieren, Apps ohne Benachrichtigung auf "
        "deinem Gerät installieren und Protokolldaten lesen.",
        "Il debug USB è progettato solo a scopo di sviluppo. Utilizzalo per copiare dati tra "
        "il computer e il dispositivo, installare app sul dispositivo senza notifica e leggere "
        "i dati dei log.",
        "A depuração USB destina-se apenas a fins de desenvolvimento. Utilize-a para copiar "
        "dados entre o computador e o dispositivo, instalar aplicações no dispositivo sem "
        "notificação e ler dados de registo."),
    "Allow wireless debugging?": ("¿Permitir depuración inalámbrica?",
                                  "Autoriser le débogage sans fil ?",
                                  "Kabelloses Debugging zulassen?",
                                  "Consentire debug wireless?",
                                  "Permitir depuração sem fios?"),
    "Wireless debugging is intended for development purposes only. While it is on, computers "
    "on the same network can ask to connect to this device on port {port}. Each one still has "
    "to be allowed on this screen, and the connection is not encrypted, so use it only on a "
    "network you trust.": (
        "La depuración inalámbrica solo está indicada para actividades de desarrollo. Mientras "
        "esté activada, los ordenadores de la misma red pueden pedir conectarse a este "
        "dispositivo en el puerto {port}. Cada uno debe permitirse en esta pantalla y la conexión "
        "no está cifrada, así que úsala solo en una red de confianza.",
        "Le débogage sans fil est conçu uniquement pour le développement. Tant qu’il est activé, "
        "les ordinateurs du même réseau peuvent demander à se connecter à cet appareil sur le "
        "port {port}. Chacun doit encore être autorisé sur cet écran, et la connexion n’est pas "
        "chiffrée : utilisez-le uniquement sur un réseau de confiance.",
        "Kabelloses Debugging ist nur für Entwicklungszwecke vorgesehen. Solange es aktiv ist, "
        "können Computer im selben Netzwerk eine Verbindung zu diesem Gerät auf Port {port} "
        "anfragen. Jeder muss weiterhin auf diesem Bildschirm erlaubt werden, und die Verbindung "
        "ist nicht verschlüsselt; nutze es nur in einem vertrauenswürdigen Netzwerk.",
        "Il debug wireless è progettato solo a scopo di sviluppo. Quando è attivo, i computer "
        "della stessa rete possono chiedere di connettersi a questo dispositivo sulla porta "
        "{port}. Ognuno deve comunque essere consentito su questo schermo e la connessione non è "
        "crittografata: usalo solo su una rete attendibile.",
        "A depuração sem fios destina-se apenas a fins de desenvolvimento. Enquanto estiver "
        "ativa, os computadores na mesma rede podem pedir para ligar a este dispositivo na porta "
        "{port}. Cada um tem de ser permitido neste ecrã e a ligação não é encriptada, por isso "
        "use-a apenas numa rede de confiança."),
    "Revoke access to USB debugging from all computers you've previously authorised?": (
        "¿Quieres revocar el acceso a la depuración por USB de todos los ordenadores que has "
        "autorizado anteriormente?",
        "Révoquer l’accès au débogage USB pour tous les ordinateurs précédemment autorisés ?",
        "Zugriff auf USB-Debugging für alle zuvor autorisierten Computer aufheben?",
        "Revocare l’accesso al debug USB da tutti i computer precedentemente autorizzati?",
        "Revogar o acesso à depuração USB de todos os computadores autorizados anteriormente?"),
    "Debugging could not be changed": (
        "No se ha podido cambiar la depuración", "Impossible de modifier le débogage",
        "Debugging konnte nicht geändert werden", "Impossibile modificare il debug",
        "Não foi possível alterar a depuração"),
    "Close": ("Cerrar", "Fermer", "Schließen", "Chiudi", "Fechar"),
    "Cancel": ("Cancelar", "Annuler", "Abbrechen", "Annulla", "Cancelar"),
    "OK": ("Aceptar", "OK", "OK", "OK", "OK"),
    "Allow": ("Permitir", "Autoriser", "Zulassen", "Consenti", "Permitir"),
    "The computer's RSA key fingerprint is:": (
        "La huella digital de la clave RSA del ordenador es:",
        "Empreinte numérique de la clé RSA de l’ordinateur :",
        "Fingerabdruck des RSA-Schlüssels deines Computers:",
        "L’impronta della chiave RSA del computer è:",
        "A impressão digital da chave RSA do computador é:"),
    "Always allow from this computer": (
        "Permitir siempre desde este ordenador", "Toujours autoriser cet ordinateur",
        "Von diesem Computer immer zulassen", "Consenti sempre da questo computer",
        "Permitir sempre a partir deste computador"),
    # Sleep mode
    "Sleep": ("Suspensión", "Veille", "Ruhezustand", "Sospensione", "Suspensão"),
    "This tablet uses light sleep. Deep sleep saves no more battery here and has failed "
    "to wake, so it is for debugging only.": (
        "Esta tablet usa la suspensión ligera. Aquí la suspensión profunda no ahorra más "
        "batería y no ha llegado a despertar, así que es solo para depuración.",
        "Cette tablette utilise la veille légère. Ici, la veille profonde n’économise pas "
        "plus de batterie et ne s’est parfois pas réveillée : elle sert uniquement au "
        "débogage.",
        "Dieses Tablet nutzt den leichten Ruhezustand. Der tiefe Ruhezustand spart hier "
        "nicht mehr Akku und ist schon nicht wieder aufgewacht, daher ist er nur zum "
        "Debuggen gedacht.",
        "Questo tablet usa la sospensione leggera. Qui la sospensione profonda non fa "
        "risparmiare più batteria e a volte non si è riattivata, quindi serve solo per il "
        "debug.",
        "Este tablet usa a suspensão leve. Aqui a suspensão profunda não poupa mais "
        "bateria e já falhou ao acordar, por isso serve apenas para depuração."),
    "Deep sleep": ("Suspensión profunda", "Veille profonde", "Tiefer Ruhezustand",
                   "Sospensione profonda", "Suspensão profunda"),
    "Use deep sleep instead of light sleep": (
        "Usar la suspensión profunda en lugar de la ligera",
        "Utiliser la veille profonde au lieu de la veille légère",
        "Tiefen statt leichten Ruhezustand verwenden",
        "Usa la sospensione profonda invece di quella leggera",
        "Usar a suspensão profunda em vez da leve"),
    "Sleep mode in use": ("Modo de suspensión en uso", "Mode de veille utilisé",
                          "Verwendeter Ruhezustand", "Modalità di sospensione in uso",
                          "Modo de suspensão em uso"),
    "Light sleep": ("Suspensión ligera", "Veille légère", "Leichter Ruhezustand",
                    "Sospensione leggera", "Suspensão leve"),
    "Use deep sleep?": ("¿Usar la suspensión profunda?", "Utiliser la veille profonde ?",
                        "Tiefen Ruhezustand verwenden?", "Usare la sospensione profonda?",
                        "Usar a suspensão profunda?"),
    "Deep sleep is intended for debugging only. On this tablet it saves no battery over "
    "light sleep, and it has failed to wake: the tablet then looks switched off until it "
    "is forced to restart, and unsaved work is lost.": (
        "La suspensión profunda está pensada solo para depuración. En esta tablet no ahorra "
        "más batería que la ligera y no ha llegado a despertar: la tablet parece apagada "
        "hasta que se fuerza un reinicio, y se pierde el trabajo sin guardar.",
        "La veille profonde est destinée uniquement au débogage. Sur cette tablette, elle "
        "n’économise pas plus de batterie que la veille légère et ne s’est parfois pas "
        "réveillée : la tablette semble alors éteinte jusqu’à un redémarrage forcé, et le "
        "travail non enregistré est perdu.",
        "Der tiefe Ruhezustand ist nur zum Debuggen gedacht. Auf diesem Tablet spart er "
        "nicht mehr Akku als der leichte und ist schon nicht wieder aufgewacht: Das Tablet "
        "wirkt dann ausgeschaltet, bis ein Neustart erzwungen wird, und nicht gespeicherte "
        "Arbeit geht verloren.",
        "La sospensione profonda è pensata solo per il debug. Su questo tablet non fa "
        "risparmiare più batteria di quella leggera e a volte non si è riattivata: il "
        "tablet sembra allora spento finché non si forza il riavvio, e il lavoro non "
        "salvato va perso.",
        "A suspensão profunda destina-se apenas a depuração. Neste tablet não poupa mais "
        "bateria do que a leve e já falhou ao acordar: o tablet parece então desligado até "
        "ser forçado a reiniciar, e o trabalho não guardado perde-se."),
    "Sleep mode could not be changed": (
        "No se ha podido cambiar el modo de suspensión",
        "Impossible de modifier le mode de veille",
        "Ruhezustand konnte nicht geändert werden",
        "Impossibile modificare la modalità di sospensione",
        "Não foi possível alterar o modo de suspensão"),
    # Speaker protection (speaker_protection.py)
    "Speaker protection": ("Protección de los altavoces", "Protection des haut-parleurs",
                           "Lautsprecherschutz", "Protezione degli altoparlanti",
                           "Proteção dos altifalantes"),
    "The amplifiers' DSP protection, which keeps the speakers within safe temperature and "
    "movement using this tablet's factory calibration.": (
        "La protección DSP de los amplificadores, que mantiene la temperatura y el movimiento "
        "de los altavoces dentro de límites seguros con la calibración de fábrica de esta tableta.",
        "La protection DSP des amplificateurs, qui maintient la température et le mouvement des "
        "haut-parleurs dans des limites sûres grâce à l’étalonnage d’usine de cette tablette.",
        "Der DSP-Schutz der Verstärker, der Temperatur und Auslenkung der Lautsprecher mit der "
        "Werkskalibrierung dieses Tablets in sicheren Grenzen hält.",
        "La protezione DSP degli amplificatori, che mantiene temperatura e movimento degli "
        "altoparlanti entro limiti sicuri con la calibrazione di fabbrica di questo tablet.",
        "A proteção DSP dos amplificadores, que mantém a temperatura e o movimento dos "
        "altifalantes dentro de limites seguros com a calibração de fábrica deste tablet."),
    "Calibration": ("Calibración", "Étalonnage", "Kalibrierung", "Calibrazione", "Calibração"),
    "Rear left speaker": ("Altavoz trasero izquierdo", "Haut-parleur arrière gauche",
                          "Lautsprecher hinten links", "Altoparlante posteriore sinistro",
                          "Altifalante traseiro esquerdo"),
    "Front left speaker": ("Altavoz delantero izquierdo", "Haut-parleur avant gauche",
                           "Lautsprecher vorne links", "Altoparlante anteriore sinistro",
                           "Altifalante dianteiro esquerdo"),
    "Rear right speaker": ("Altavoz trasero derecho", "Haut-parleur arrière droit",
                           "Lautsprecher hinten rechts", "Altoparlante posteriore destro",
                           "Altifalante traseiro direito"),
    "Front right speaker": ("Altavoz delantero derecho", "Haut-parleur avant droit",
                            "Lautsprecher vorne rechts", "Altoparlante anteriore destro",
                            "Altifalante dianteiro direito"),
    "Working": ("Funcionando", "Actif", "Aktiv", "In funzione", "A funcionar"),
    "Applied on all four speakers": ("Aplicada en los cuatro altavoces",
                                     "Appliqué aux quatre haut-parleurs",
                                     "Auf alle vier Lautsprecher angewendet",
                                     "Applicata a tutti e quattro gli altoparlanti",
                                     "Aplicada aos quatro altifalantes"),
    "Loaded": ("Cargada", "Chargé", "Geladen", "Caricata", "Carregada"),
    "Confirmed once some sound has played": (
        "Se confirma cuando haya sonado algo", "Confirmé dès qu’un son a été joué",
        "Wird bestätigt, sobald etwas abgespielt wurde",
        "Confermata dopo la riproduzione di un suono",
        "Confirmada depois de reproduzir algum som"),
    "Not applied": ("No aplicada", "Non appliqué", "Nicht angewendet", "Non applicata",
                    "Não aplicada"),
    "The firmware is using its default calibration: {speakers}": (
        "El firmware usa su calibración predeterminada: {speakers}",
        "Le micrologiciel utilise son étalonnage par défaut : {speakers}",
        "Die Firmware verwendet ihre Standardkalibrierung: {speakers}",
        "Il firmware usa la calibrazione predefinita: {speakers}",
        "O firmware está a usar a calibração predefinida: {speakers}"),
    "No factory calibration on this tablet; the speakers stay unprotected and capped": (
        "Esta tableta no tiene calibración de fábrica; los altavoces siguen sin protección y "
        "limitados",
        "Aucun étalonnage d’usine sur cette tablette ; les haut-parleurs restent sans protection "
        "et limités",
        "Keine Werkskalibrierung auf diesem Tablet; die Lautsprecher bleiben ungeschützt und "
        "begrenzt",
        "Nessuna calibrazione di fabbrica su questo tablet; gli altoparlanti restano senza "
        "protezione e limitati",
        "Este tablet não tem calibração de fábrica; os altifalantes ficam sem proteção e "
        "limitados"),
    "Not plausible": ("No plausible", "Non plausible", "Nicht plausibel", "Non plausibile",
                      "Não plausível"),
    "{detail}; the speakers stay unprotected and capped": (
        "{detail}; los altavoces siguen sin protección y limitados",
        "{detail} ; les haut-parleurs restent sans protection et limités",
        "{detail}; die Lautsprecher bleiben ungeschützt und begrenzt",
        "{detail}; gli altoparlanti restano senza protezione e limitati",
        "{detail}; os altifalantes ficam sem proteção e limitados"),
    "Applied": ("Aplicada", "Appliqué", "Angewendet", "Applicata", "Aplicada"),
    "Default": ("Predeterminada", "Par défaut", "Standard", "Predefinita", "Predefinida"),
    "Not yet confirmed": ("Aún sin confirmar", "Pas encore confirmé", "Noch nicht bestätigt",
                          "Non ancora confermata", "Ainda não confirmada"),
    "Resistance code {value}": ("Código de resistencia {value}", "Code de résistance {value}",
                                "Widerstandscode {value}", "Codice di resistenza {value}",
                                "Código de resistência {value}"),
    'Reset': ('Restablecer', 'Réinitialiser', 'Zurücksetzen', 'Ripristina', 'Repor'),
    'Wi-Fi': ('Wi-Fi', 'Wi-Fi', 'WLAN', 'Wi-Fi', 'Wi-Fi'),
    'USB': ('USB', 'USB', 'USB', 'USB', 'USB'),
    'Audio': ('Audio', 'Audio', 'Audio', 'Audio', 'Áudio'),
    'Galaxy Companion': ('Galaxy Companion', 'Galaxy Companion', 'Galaxy Companion', 'Galaxy Companion', 'Galaxy Companion'),
    'Display': ('Pantalla', 'Écran', 'Display', 'Schermo', 'Ecrã'),
    'Current refresh rate': ('Frecuencia de actualización actual', 'Fréquence de rafraîchissement actuelle', 'Aktuelle Bildwiederholrate', 'Frequenza di aggiornamento attuale', 'Taxa de atualização atual'),
    'Panel drive: {hz} Hz': ('Funcionamiento del panel: {hz} Hz', 'Pilotage de la dalle : {hz} Hz', 'Panelansteuerung: {hz} Hz', 'Pilotaggio del pannello: {hz} Hz', 'Funcionamento do painel: {hz} Hz'),
    "The reader's optical data (egoptbds.dat). This tablet's own comes from Android or from a file on the Fingerprint page.": ('Los datos ópticos del lector (egoptbds.dat). Los de esta tableta proceden de Android o de un archivo en la página Huella digital.', 'Les données optiques du lecteur (egoptbds.dat). Celles de cette tablette viennent d’Android ou d’un fichier sur la page Empreinte digitale.', 'Die optischen Daten des Sensors (egoptbds.dat). Die dieses Tablets kommen aus Android oder aus einer Datei auf der Seite Fingerabdruck.', 'I dati ottici del lettore (egoptbds.dat). Quelli di questo tablet provengono da Android o da un file nella pagina Impronta digitale.', 'Os dados óticos do leitor (egoptbds.dat). Os deste tablet vêm do Android ou de um ficheiro na página Impressão digital.'),
    'Optical data in use': ('Datos ópticos en uso', 'Données optiques utilisées', 'Verwendete optische Daten', 'Dati ottici in uso', 'Dados óticos em uso'),
    'Hide the generic data warning': ('Ocultar el aviso de datos genéricos', 'Masquer l’avertissement des données génériques', 'Warnung zu generischen Daten ausblenden', 'Nascondi l’avviso dei dati generici', 'Ocultar o aviso de dados genéricos'),
    'Do not warn on the Fingerprint page while the generic file is in use': ('No avisar en la página Huella digital mientras se usa el archivo genérico', 'Ne pas avertir sur la page Empreinte digitale pendant l’utilisation du fichier générique', 'Auf der Seite Fingerabdruck nicht warnen, solange die generische Datei verwendet wird', 'Non avvisare nella pagina Impronta digitale mentre è in uso il file generico', 'Não avisar na página Impressão digital enquanto o ficheiro genérico estiver em uso'),
    'Reset to the generic data': ('Restablecer los datos genéricos', 'Revenir aux données génériques', 'Auf generische Daten zurücksetzen', 'Ripristina i dati generici', 'Repor os dados genéricos'),
    "Replace this tablet's file with the generic one": ('Sustituir el archivo de esta tableta por el genérico', 'Remplacer le fichier de cette tablette par le fichier générique', 'Die Datei dieses Tablets durch die generische ersetzen', 'Sostituisci il file di questo tablet con quello generico', 'Substituir o ficheiro deste tablet pelo genérico'),
    'Use the generic fingerprint data?': ('¿Usar los datos genéricos de huella digital?', 'Utiliser les données d’empreinte génériques ?', 'Generische Fingerabdruckdaten verwenden?', 'Usare i dati generici dell’impronta?', 'Usar os dados genéricos da impressão digital?'),
    "This tablet's own file is removed. Android's is copied again the next time you ask the dual-boot app to, or choose a file on the Fingerprint page.": ('Se elimina el archivo de esta tableta. El de Android se vuelve a copiar cuando se lo pidas a la aplicación de arranque dual, o elige un archivo en la página Huella digital.', 'Le fichier de cette tablette est supprimé. Celui d’Android est recopié quand vous le demandez à l’application de double démarrage, ou choisissez un fichier sur la page Empreinte digitale.', 'Die Datei dieses Tablets wird entfernt. Die von Android wird erneut kopiert, wenn Sie die Dualboot-App darum bitten, oder wählen Sie eine Datei auf der Seite Fingerabdruck.', 'Il file di questo tablet viene rimosso. Quello di Android viene ricopiato quando lo chiedi all’app di doppio avvio, oppure scegli un file nella pagina Impronta digitale.', 'O ficheiro deste tablet é removido. O do Android é copiado novamente quando o pedir à aplicação de arranque duplo, ou escolha um ficheiro na página Impressão digital.'),
    'The fingerprint data could not be reset': ('No se pudieron restablecer los datos de huella digital', 'Impossible de réinitialiser les données d’empreinte', 'Die Fingerabdruckdaten konnten nicht zurückgesetzt werden', 'Impossibile ripristinare i dati dell’impronta', 'Não foi possível repor os dados da impressão digital'),
    'Generic (from another S9+)': ('Genéricos (de otra S9+)', 'Génériques (d’une autre S9+)', 'Generisch (von einem anderen S9+)', 'Generici (da un altro S9+)', 'Genéricos (de outro S9+)'),
    "This tablet's, from Android": ('De esta tableta, desde Android', 'De cette tablette, depuis Android', 'Von diesem Tablet, aus Android', 'Di questo tablet, da Android', 'Deste tablet, do Android'),
    "This tablet's, from a file": ('De esta tableta, desde un archivo', 'De cette tablette, depuis un fichier', 'Von diesem Tablet, aus einer Datei', 'Di questo tablet, da un file', 'Deste tablet, de um ficheiro'),
    "This tablet's, from EFS": ('De esta tableta, desde EFS', 'De cette tablette, depuis EFS', 'Von diesem Tablet, aus EFS', 'Di questo tablet, da EFS', 'Deste tablet, da EFS'),
    'Not provisioned yet': ('Aún no preparados', 'Pas encore préparées', 'Noch nicht eingerichtet', 'Non ancora preparati', 'Ainda não preparados'),
    'Generic fingerprint data in use': ('Datos de huella digital genéricos en uso', 'Données d’empreinte génériques utilisées', 'Generische Fingerabdruckdaten in Verwendung', 'Dati generici dell’impronta in uso', 'Dados genéricos da impressão digital em uso'),
    "The reader works best with this tablet's own calibration file. Start Android once with the dual-boot app installed and it is copied over automatically, or choose this tablet's egoptbds.dat file.": ('El lector funciona mejor con el archivo de calibración de esta tableta. Inicia Android una vez con la aplicación de arranque dual instalada y se copia automáticamente, o elige el archivo egoptbds.dat de esta tableta.', 'Le lecteur fonctionne mieux avec le fichier de calibrage de cette tablette. Démarrez Android une fois avec l’application de double démarrage installée et il est copié automatiquement, ou choisissez le fichier egoptbds.dat de cette tablette.', 'Der Sensor funktioniert am besten mit der Kalibrierungsdatei dieses Tablets. Starten Sie Android einmal mit installierter Dualboot-App, dann wird sie automatisch kopiert, oder wählen Sie die Datei egoptbds.dat dieses Tablets.', 'Il lettore funziona meglio con il file di calibrazione di questo tablet. Avvia Android una volta con l’app di doppio avvio installata e viene copiato automaticamente, oppure scegli il file egoptbds.dat di questo tablet.', 'O leitor funciona melhor com o ficheiro de calibração deste tablet. Inicie o Android uma vez com a aplicação de arranque duplo instalada e é copiado automaticamente, ou escolha o ficheiro egoptbds.dat deste tablet.'),
    'Choose egoptbds.dat': ('Elegir egoptbds.dat', 'Choisir egoptbds.dat', 'egoptbds.dat wählen', 'Scegli egoptbds.dat', 'Escolher egoptbds.dat'),
    'The file must be named egoptbds.dat.': ('El archivo debe llamarse egoptbds.dat.', 'Le fichier doit s’appeler egoptbds.dat.', 'Die Datei muss egoptbds.dat heißen.', 'Il file deve chiamarsi egoptbds.dat.', 'O ficheiro tem de se chamar egoptbds.dat.'),
    'The fingerprint data could not be used': ('No se pudieron usar los datos de huella digital', 'Impossible d’utiliser les données d’empreinte', 'Die Fingerabdruckdaten konnten nicht verwendet werden', 'Impossibile usare i dati dell’impronta', 'Não foi possível usar os dados da impressão digital'),
    'Bug report': ('Informe de errores', 'Rapport de bug', 'Fehlerbericht', 'Segnalazione di bug', 'Relatório de erros'),
    'Create a bug report': ('Crear un informe de errores', 'Créer un rapport de bug', 'Fehlerbericht erstellen', 'Crea una segnalazione di bug', 'Criar um relatório de erros'),
    'Collect logs into a zip in your home folder': ('Reunir los registros en un zip en tu carpeta personal', 'Rassembler les journaux dans un zip dans votre dossier personnel', 'Protokolle in einer ZIP-Datei im persönlichen Ordner sammeln', 'Raccogli i log in uno zip nella cartella home', 'Reunir os registos num zip na pasta pessoal'),
    "Choose what to record. Package versions are always included. Wi-Fi network names, hardware addresses, your user name and the tablet's serial number are replaced before anything is saved. The zip is saved in your home folder.": ('Elige qué registrar. Las versiones de los paquetes se incluyen siempre. Los nombres de redes Wi-Fi, las direcciones de hardware, tu nombre de usuario y el número de serie de la tableta se sustituyen antes de guardar nada. El zip se guarda en tu carpeta personal.', 'Choisissez quoi enregistrer. Les versions des paquets sont toujours incluses. Les noms de réseaux Wi-Fi, les adresses matérielles, votre nom d’utilisateur et le numéro de série de la tablette sont remplacés avant tout enregistrement. Le zip est enregistré dans votre dossier personnel.', 'Wählen Sie, was aufgezeichnet wird. Paketversionen sind immer enthalten. WLAN-Namen, Hardwareadressen, Ihr Benutzername und die Seriennummer des Tablets werden vor dem Speichern ersetzt. Die ZIP-Datei wird im persönlichen Ordner gespeichert.', 'Scegli cosa registrare. Le versioni dei pacchetti sono sempre incluse. Nomi delle reti Wi-Fi, indirizzi hardware, nome utente e numero di serie del tablet vengono sostituiti prima del salvataggio. Lo zip viene salvato nella cartella home.', 'Escolha o que registar. As versões dos pacotes são sempre incluídas. Os nomes das redes Wi-Fi, os endereços de hardware, o seu nome de utilizador e o número de série do tablet são substituídos antes de guardar. O zip é guardado na pasta pessoal.'),
    'Record everything': ('Registrar todo', 'Tout enregistrer', 'Alles aufzeichnen', 'Registra tutto', 'Registar tudo'),
    'Create bug report': ('Crear informe', 'Créer le rapport', 'Bericht erstellen', 'Crea segnalazione', 'Criar relatório'),
    'Recording…': ('Registrando…', 'Enregistrement…', 'Wird aufgezeichnet…', 'Registrazione…', 'A registar…'),
    'Show in Files': ('Mostrar en Archivos', 'Afficher dans Fichiers', 'In Dateien anzeigen', 'Mostra in File', 'Mostrar em Ficheiros'),
    'Bug report saved': ('Informe guardado', 'Rapport enregistré', 'Fehlerbericht gespeichert', 'Segnalazione salvata', 'Relatório guardado'),
    'Check it before you share it: logs can still mention files or programs you used.': ('Revísalo antes de compartirlo: los registros aún pueden mencionar archivos o programas que usaste.', 'Vérifiez-le avant de le partager : les journaux peuvent encore mentionner des fichiers ou programmes utilisés.', 'Prüfen Sie ihn vor dem Teilen: Protokolle können noch Dateien oder Programme nennen, die Sie verwendet haben.', 'Controllala prima di condividerla: i log possono ancora citare file o programmi usati.', 'Verifique antes de partilhar: os registos ainda podem mencionar ficheiros ou programas que usou.'),
    'No bug report was made.': ('No se creó ningún informe.', 'Aucun rapport n’a été créé.', 'Es wurde kein Fehlerbericht erstellt.', 'Nessuna segnalazione creata.', 'Nenhum relatório foi criado.'),
    'The bug report could not be made': ('No se pudo crear el informe de errores', 'Impossible de créer le rapport de bug', 'Der Fehlerbericht konnte nicht erstellt werden', 'Impossibile creare la segnalazione di bug', 'Não foi possível criar o relatório de erros'),
    'Bluetooth and S Pen': ('Bluetooth y S Pen', 'Bluetooth et S Pen', 'Bluetooth und S Pen', 'Bluetooth e S Pen', 'Bluetooth e S Pen'),
    'Booting and dual boot': ('Arranque y arranque dual', 'Démarrage et double démarrage', 'Start und Dualboot', 'Avvio e doppio avvio', 'Arranque e arranque duplo'),
    'Screen and touch': ('Pantalla y táctil', 'Écran et tactile', 'Bildschirm und Touch', 'Schermo e touch', 'Ecrã e toque'),
    'Battery and charging': ('Batería y carga', 'Batterie et charge', 'Akku und Laden', 'Batteria e ricarica', 'Bateria e carregamento'),
    'Temperature and performance': ('Temperatura y rendimiento', 'Température et performances', 'Temperatur und Leistung', 'Temperatura e prestazioni', 'Temperatura e desempenho'),
    'Cameras': ('Cámaras', 'Caméras', 'Kameras', 'Fotocamere', 'Câmaras'),
    'Keyboard cover': ('Funda con teclado', 'Étui clavier', 'Tastaturhülle', 'Cover con tastiera', 'Capa com teclado'),
    'Full journal of this boot': ('Registro completo de este arranque', 'Journal complet de ce démarrage', 'Vollständiges Journal dieses Starts', 'Journal completo di questo avvio', 'Registo completo deste arranque'),
    'Wi-Fi logs, Wi-Fi in sleep and whether it worked. Network names are replaced.': ('Registros de Wi-Fi, Wi-Fi en suspensión y si funcionó. Los nombres de red se sustituyen.', 'Journaux Wi-Fi, Wi-Fi en veille et son bon fonctionnement. Les noms de réseau sont remplacés.', 'WLAN-Protokolle, WLAN im Ruhezustand und ob es funktioniert hat. Netzwerknamen werden ersetzt.', 'Log Wi-Fi, Wi-Fi in sospensione e se ha funzionato. I nomi di rete vengono sostituiti.', 'Registos de Wi-Fi, Wi-Fi em suspensão e se funcionou. Os nomes das redes são substituídos.'),
    "Bluetooth logs and the S Pen's connection.": ('Registros de Bluetooth y la conexión del S Pen.', 'Journaux Bluetooth et connexion du S Pen.', 'Bluetooth-Protokolle und die Verbindung des S Pen.', 'Log Bluetooth e connessione della S Pen.', 'Registos de Bluetooth e ligação da S Pen.'),
    'Boot logs, dual boot, and whether Android can be started.': ('Registros de arranque, arranque dual y si se puede iniciar Android.', 'Journaux de démarrage, double démarrage et possibilité de démarrer Android.', 'Startprotokolle, Dualboot und ob Android gestartet werden kann.', 'Log di avvio, doppio avvio e se Android può essere avviato.', 'Registos de arranque, arranque duplo e se o Android pode ser iniciado.'),
    'Fingerprint logs, a reader test and the files it needs.': ('Registros de huella digital, una prueba del lector y los archivos que necesita.', 'Journaux d’empreinte, un test du lecteur et les fichiers nécessaires.', 'Fingerabdruck-Protokolle, ein Sensortest und die benötigten Dateien.', 'Log dell’impronta, un test del lettore e i file necessari.', 'Registos de impressão digital, um teste do leitor e os ficheiros necessários.'),
    'Speaker and microphone logs and the speaker calibration.': ('Registros de altavoces y micrófonos y la calibración de los altavoces.', 'Journaux des haut-parleurs et micros et calibrage des haut-parleurs.', 'Lautsprecher- und Mikrofonprotokolle und die Lautsprecherkalibrierung.', 'Log di altoparlanti e microfoni e calibrazione degli altoparlanti.', 'Registos de altifalantes e microfones e calibração dos altifalantes.'),
    'USB, adb and MTP logs and the USB data switch.': ('Registros de USB, adb y MTP y el interruptor de datos USB.', 'Journaux USB, adb et MTP et interrupteur de données USB.', 'USB-, adb- und MTP-Protokolle und der USB-Datenschalter.', 'Log USB, adb e MTP e interruttore dati USB.', 'Registos de USB, adb e MTP e o interruptor de dados USB.'),
    'Sleep logs and wake-up statistics.': ('Registros de suspensión y estadísticas de activación.', 'Journaux de veille et statistiques de réveil.', 'Ruhezustandsprotokolle und Aufwachstatistiken.', 'Log di sospensione e statistiche di risveglio.', 'Registos de suspensão e estatísticas de ativação.'),
    'Display, touchscreen and GNOME Shell logs.': ('Registros de pantalla, pantalla táctil y GNOME Shell.', 'Journaux de l’écran, de l’écran tactile et de GNOME Shell.', 'Display-, Touchscreen- und GNOME-Shell-Protokolle.', 'Log di schermo, touchscreen e GNOME Shell.', 'Registos do ecrã, ecrã tátil e GNOME Shell.'),
    'Sensor logs and a snapshot of the readings.': ('Registros de sensores y una instantánea de las lecturas.', 'Journaux des capteurs et instantané des mesures.', 'Sensorprotokolle und eine Momentaufnahme der Messwerte.', 'Log dei sensori e un’istantanea delle letture.', 'Registos dos sensores e um instantâneo das leituras.'),
    'Battery, charger and charge limit state.': ('Estado de la batería, el cargador y el límite de carga.', 'État de la batterie, du chargeur et de la limite de charge.', 'Zustand von Akku, Ladegerät und Ladelimit.', 'Stato di batteria, caricatore e limite di carica.', 'Estado da bateria, do carregador e do limite de carga.'),
    'Temperatures, CPU and GPU frequencies and running processes.': ('Temperaturas, frecuencias de CPU y GPU y procesos en ejecución.', 'Températures, fréquences CPU et GPU et processus en cours.', 'Temperaturen, CPU- und GPU-Frequenzen und laufende Prozesse.', 'Temperature, frequenze di CPU e GPU e processi in esecuzione.', 'Temperaturas, frequências de CPU e GPU e processos em execução.'),
    'Camera logs and the cameras found.': ('Registros de cámara y las cámaras encontradas.', 'Journaux des caméras et caméras trouvées.', 'Kameraprotokolle und die gefundenen Kameras.', 'Log delle fotocamere e fotocamere trovate.', 'Registos das câmaras e câmaras encontradas.'),
    'Cover keyboard logs and input devices.': ('Registros de la funda con teclado y dispositivos de entrada.', 'Journaux de l’étui clavier et périphériques d’entrée.', 'Tastaturhüllen-Protokolle und Eingabegeräte.', 'Log della cover con tastiera e dispositivi di input.', 'Registos da capa com teclado e dispositivos de entrada.'),
    "Galaxy Companion's logs and settings.": ('Registros y ajustes de Galaxy Companion.', 'Journaux et réglages de Galaxy Companion.', 'Protokolle und Einstellungen von Galaxy Companion.', 'Log e impostazioni di Galaxy Companion.', 'Registos e definições do Galaxy Companion.'),
    'Everything logged since the tablet started. Large.': ('Todo lo registrado desde que se inició la tableta. Grande.', 'Tout ce qui a été journalisé depuis le démarrage. Volumineux.', 'Alles seit dem Start des Tablets Protokollierte. Groß.', 'Tutto ciò che è stato registrato dall’avvio del tablet. Grande.', 'Tudo o que foi registado desde o arranque do tablet. Grande.'),
}
