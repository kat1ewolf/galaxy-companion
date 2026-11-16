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
}
