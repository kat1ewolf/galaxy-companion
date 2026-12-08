# SPDX-License-Identifier: MIT
"""Subsystems page catalogue: (es, fr, de, it, pt)."""

TRANSLATIONS = {
    "Subsystems": ("Subsistemas", "Sous-systèmes", "Subsysteme", "Sottosistemi", "Subsistemas"),
    "Run programs made for other systems. Each subsystem is downloaded only when you install it, and can be removed again.": (
        "Ejecuta programas hechos para otros sistemas. Cada subsistema solo se descarga al instalarlo y se puede volver a quitar.",
        "Exécutez des programmes conçus pour d'autres systèmes. Chaque sous-système n'est téléchargé que lorsque vous l'installez, et peut être retiré.",
        "Programme für andere Systeme ausführen. Jedes Subsystem wird erst bei der Installation heruntergeladen und lässt sich wieder entfernen.",
        "Esegui programmi creati per altri sistemi. Ogni sottosistema viene scaricato solo quando lo installi e può essere rimosso.",
        "Execute programas feitos para outros sistemas. Cada subsistema só é transferido quando o instala, e pode ser removido de novo."),
    "x86 programs": ("Programas x86", "Programmes x86", "x86-Programme", "Programmi x86", "Programas x86"),
    "Run Linux programs built for Intel and AMD processors, with FEX. They start like any other program.": (
        "Ejecuta programas de Linux hechos para procesadores Intel y AMD, con FEX. Se abren como cualquier otro programa.",
        "Exécutez des programmes Linux conçus pour les processeurs Intel et AMD, avec FEX. Ils se lancent comme n'importe quel autre programme.",
        "Linux-Programme für Intel- und AMD-Prozessoren mit FEX ausführen. Sie starten wie jedes andere Programm.",
        "Esegui programmi Linux creati per processori Intel e AMD, con FEX. Si avviano come qualsiasi altro programma.",
        "Execute programas Linux feitos para processadores Intel e AMD, com o FEX. Abrem como qualquer outro programa."),
    "x86 support": ("Compatibilidad x86", "Prise en charge x86", "x86-Unterstützung", "Supporto x86", "Suporte x86"),
    "Run x86 programs automatically": (
        "Ejecutar programas x86 automáticamente", "Lancer les programmes x86 automatiquement",
        "x86-Programme automatisch ausführen", "Esegui automaticamente i programmi x86",
        "Executar programas x86 automaticamente"),
    "Start x86 programs directly, the same way as programs made for this tablet.": (
        "Abre los programas x86 directamente, igual que los programas hechos para esta tableta.",
        "Lancez les programmes x86 directement, comme les programmes conçus pour cette tablette.",
        "x86-Programme direkt starten, genauso wie Programme für dieses Tablet.",
        "Avvia i programmi x86 direttamente, come i programmi creati per questo tablet.",
        "Abra os programas x86 diretamente, tal como os programas feitos para este tablet."),
    "x86 settings": ("Ajustes de x86", "Réglages x86", "x86-Einstellungen", "Impostazioni x86", "Definições x86"),
    "Changes apply to x86 programs started afterwards.": (
        "Los cambios se aplican a los programas x86 que se abran después.",
        "Les modifications s'appliquent aux programmes x86 lancés ensuite.",
        "Änderungen gelten für danach gestartete x86-Programme.",
        "Le modifiche valgono per i programmi x86 avviati in seguito.",
        "As alterações aplicam-se aos programas x86 abertos depois."),
    "Memory ordering": ("Orden de memoria", "Ordre mémoire", "Speicherreihenfolge", "Ordinamento della memoria", "Ordenação da memória"),
    "x86 processors keep memory accesses in order; this tablet's does not, so FEX adds the ordering.": (
        "Los procesadores x86 mantienen en orden los accesos a memoria; el de esta tableta no, así que FEX añade ese orden.",
        "Les processeurs x86 conservent l'ordre des accès mémoire ; celui de cette tablette non, donc FEX l'ajoute.",
        "x86-Prozessoren halten Speicherzugriffe in Reihenfolge, der Prozessor dieses Tablets nicht; FEX ergänzt die Reihenfolge.",
        "I processori x86 mantengono in ordine gli accessi alla memoria; quello di questo tablet no, quindi FEX aggiunge l'ordinamento.",
        "Os processadores x86 mantêm os acessos à memória em ordem; o deste tablet não, por isso o FEX acrescenta essa ordem."),
    "Standard": ("Estándar", "Standard", "Standard", "Standard", "Padrão"),
    "Strict (most compatible, slower)": (
        "Estricto (más compatible, más lento)", "Strict (plus compatible, plus lent)",
        "Streng (am kompatibelsten, langsamer)", "Rigoroso (più compatibile, più lento)",
        "Rigoroso (mais compatível, mais lento)"),
    "Fast (may break some programs)": (
        "Rápido (puede fallar en algunos programas)", "Rapide (peut casser certains programmes)",
        "Schnell (kann manche Programme stören)", "Veloce (può bloccare alcuni programmi)",
        "Rápido (pode falhar em alguns programas)"),
    "Graphics drivers": ("Controladores gráficos", "Pilotes graphiques", "Grafiktreiber", "Driver grafici", "Controladores gráficos"),
    "The tablet's own drivers are faster; the x86 drivers are emulated like the rest of the program.": (
        "Los controladores de la tableta son más rápidos; los x86 se emulan como el resto del programa.",
        "Les pilotes de la tablette sont plus rapides ; les pilotes x86 sont émulés comme le reste du programme.",
        "Die Treiber des Tablets sind schneller; die x86-Treiber werden wie der Rest des Programms emuliert.",
        "I driver del tablet sono più veloci; quelli x86 vengono emulati come il resto del programma.",
        "Os controladores do tablet são mais rápidos; os x86 são emulados como o resto do programa."),
    "x86 drivers (emulated)": ("Controladores x86 (emulados)", "Pilotes x86 (émulés)", "x86-Treiber (emuliert)", "Driver x86 (emulati)", "Controladores x86 (emulados)"),
    "Tablet's drivers": ("Controladores de la tableta", "Pilotes de la tablette", "Treiber des Tablets", "Driver del tablet", "Controladores do tablet"),
    "Storage used": ("Almacenamiento usado", "Stockage utilisé", "Belegter Speicher", "Spazio utilizzato", "Armazenamento usado"),
    "Not available on this device": (
        "No disponible en este dispositivo", "Non disponible sur cet appareil",
        "Auf diesem Gerät nicht verfügbar", "Non disponibile su questo dispositivo",
        "Não disponível neste dispositivo"),
    "Installed and on": ("Instalado y activado", "Installé et activé", "Installiert und an", "Installato e attivo", "Instalado e ativado"),
    "Installed, turned off": ("Instalado, desactivado", "Installé, désactivé", "Installiert, aus", "Installato, disattivato", "Instalado, desativado"),
    "Not installed · about 1 GB to download": (
        "No instalado · unos 1 GB de descarga", "Non installé · environ 1 Go à télécharger",
        "Nicht installiert · etwa 1 GB Download", "Non installato · circa 1 GB da scaricare",
        "Não instalado · cerca de 1 GB a transferir"),
    "Install": ("Instalar", "Installer", "Installieren", "Installa", "Instalar"),
    "Uninstall": ("Desinstalar", "Désinstaller", "Deinstallieren", "Disinstalla", "Desinstalar"),
    "Uninstall x86 support?": (
        "¿Desinstalar la compatibilidad x86?", "Désinstaller la prise en charge x86 ?",
        "x86-Unterstützung deinstallieren?", "Disinstallare il supporto x86?",
        "Desinstalar o suporte x86?"),
    "x86 programs will no longer start. Your own files are not removed.": (
        "Los programas x86 dejarán de abrirse. Tus archivos no se borran.",
        "Les programmes x86 ne se lanceront plus. Vos fichiers ne sont pas supprimés.",
        "x86-Programme starten dann nicht mehr. Ihre eigenen Dateien bleiben erhalten.",
        "I programmi x86 non si avvieranno più. I tuoi file non vengono rimossi.",
        "Os programas x86 deixarão de abrir. Os seus ficheiros não são apagados."),
    "Removing x86 support…": (
        "Quitando la compatibilidad x86…", "Retrait de la prise en charge x86…",
        "x86-Unterstützung wird entfernt…", "Rimozione del supporto x86…",
        "A remover o suporte x86…"),
    "Downloading and installing x86 support. This can take several minutes.": (
        "Descargando e instalando la compatibilidad x86. Puede tardar varios minutos.",
        "Téléchargement et installation de la prise en charge x86. Cela peut prendre plusieurs minutes.",
        "x86-Unterstützung wird heruntergeladen und installiert. Das kann einige Minuten dauern.",
        "Download e installazione del supporto x86. Può richiedere diversi minuti.",
        "A transferir e instalar o suporte x86. Pode demorar vários minutos."),
    "x86 support could not be installed": (
        "No se pudo instalar la compatibilidad x86", "Impossible d'installer la prise en charge x86",
        "x86-Unterstützung konnte nicht installiert werden", "Impossibile installare il supporto x86",
        "Não foi possível instalar o suporte x86"),
    "x86 support could not be removed": (
        "No se pudo quitar la compatibilidad x86", "Impossible de retirer la prise en charge x86",
        "x86-Unterstützung konnte nicht entfernt werden", "Impossibile rimuovere il supporto x86",
        "Não foi possível remover o suporte x86"),
    "x86 support could not be changed": (
        "No se pudo cambiar la compatibilidad x86", "Impossible de modifier la prise en charge x86",
        "x86-Unterstützung konnte nicht geändert werden", "Impossibile modificare il supporto x86",
        "Não foi possível alterar o suporte x86"),
    "x86 settings could not be saved": (
        "No se pudieron guardar los ajustes de x86", "Impossible d'enregistrer les réglages x86",
        "x86-Einstellungen konnten nicht gespeichert werden", "Impossibile salvare le impostazioni x86",
        "Não foi possível guardar as definições x86"),
}
