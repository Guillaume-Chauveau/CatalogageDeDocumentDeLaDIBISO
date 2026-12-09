import re
import sys
from PySide6 import QtWidgets
from PySide6.QtUiTools import QUiLoader
from PySide6 import QtGui, QtWidgets
from PySide6 import QtCore
import os

from PySide6 import QtWidgets

import Caracteristique as c
import CaracteristiqueMultiple as cm
from Parametre import getCodeConnexionAPI, validate_api_key
from Backend.bridge import process_single_image, process_single_image_consensus
from app_paths import get_data_dir, get_resource_dir, get_scan_directories


class Fiche:
    window=None
    listeDesCaracteristiques=[]
    listeDesNomDeCaracteristiques=["Article","Titre","Complement du titre","Auteur","Numero du volume","Collection","Ville","Editeur","Mention d'edition","Annee","Volume","Illustration","Dimension","Indexation Rameau","Premier Auteur","Co-Auteur","Role Auteur","Role CoAuteur","Auteur Secondaire","Role Auteur Secondaire","Nom de la Collectivite","Role de la Collectivite"]
    listeDesNomDeCaracteristiquesMultiple=["Indexation Rameau","Premier Auteur","Role Auteur","Co-Auteur","Role CoAuteur","Auteur Secondaire","Role Auteur Secondaire","Collection"]
    CHAMPS_TXT=[
        "Article",
        "Titre",
        "Titre Romanisé",
        "Complement du titre",
        "Complement du titre Romanisée",
        "Auteur",
        "Auteur Romanisé",
        "Numero du volume",
        "Numero du volume Romanisé",
        "Collection",
        "Collection Romanisée",
        "Ville",
        "Ville Romanisée",
        "Editeur",
        "Editeur Romanisé",
        "Mention d'edition",
        "Mention d'edition Romanisée",
        "Annee",
        "Volume",
        "Illustration",
        "Illustration Romanisée",
        "Dimension",
        "Indexation Rameau",
        "Premier Auteur",
        "Co-Auteur",
        "Role Auteur",
        "Role CoAuteur",
        "Auteur Secondaire",
        "Role Auteur Secondaire",
        "Nom de la Collectivite",
        "Role de la Collectivite",
        "Langue",
    ]
    UI_TO_PROMPT_FIELDS={
        "Titre": ["title"],
        "Complement du titre": ["title_complement"],
        "Numero du volume": ["volume_number"],
        "Auteur": ["authors"],
        "Collection": ["collection"],
        "Ville": ["publishers"],
        "Editeur": ["publishers"],
        "Mention d'edition": ["edition"],
        "Annee": ["date"],
        "Illustration": ["illustrations"],
        "Indexation Rameau": ["scientific_field"],
        "Premier Auteur": ["authors_parsed"],
        "Co-Auteur": ["authors_parsed"],
        "Role Auteur": ["author_titles"],
        "Role CoAuteur": ["author_titles"],
        "Auteur Secondaire": ["translators", "illustrators", "prefaciers", "editors"],
        "Role Auteur Secondaire": ["translators", "illustrators", "prefaciers", "editors"],
        "Langue": ["language"],
        "Titre Romanisé": ["romanization.title"],
        "Auteur Romanisé": ["romanization.authors"],
        "Collection Romanisée": ["romanization.collection"],
        "Ville Romanisée": ["romanization.publishers"],
        "Editeur Romanisé": ["romanization.publishers"],
        "Mention d'edition Romanisée": ["romanization.edition"],
        "Illustration Romanisée": ["romanization.illustrations"],
        "Numero du volume Romanisé": ["romanization.volume_number"],
    }
    chemain=""
    nomDuFichier=""
    INDICECHAMPSCIENTIFIQUE=13
    INDICEAUTEUR=14
    INDICEROLEAUTEUR=16
    INDICECOAUTEUR=15
    INDICEROLECOAUTEUR=17
    INDICEAUTEURSECONDAIRE=18
    INDICEROLEAUTEURSECONDAIRE=19
    INDICECOLLECTION=5
    chemainDossierDeTravail=""

    def __init__(self, nomDuFichier, w, afficherAuteur, afficherChamps, afficherCollection, chemainScan):
        self.window = w
        self.afficherAuteur = afficherAuteur
        self.afficherChamps = afficherChamps
        self.afficherCollection = afficherCollection
        self.chemain = os.path.join(get_data_dir("Doc"), str(nomDuFichier))
        self.chemainOrigine = os.path.join(get_data_dir("LLMOutput"), str(nomDuFichier))
        self.scan_directories = get_scan_directories(chemainScan)
        self.chemainDossierDeTravail = os.path.join(self.scan_directories[-1], str(nomDuFichier))
        self.nomDuFichier = nomDuFichier
        self.formulaireCollection = None
        self.listeDesCaracteristiques = []
        self.creerLignesFormulaire()
        self.lecture(self.chemain)
        self.calculeDeLaBareCentrale()
        self.setImage()
        self.extrationDesDonnéeDuTitreDuFichier()
        self.ajoutTitreDeLaFenetre()

    def clearFormRows(self):
        for row in range(self.window.gridLayout.rowCount()):
            for col in range(1, 5):
                item = self.window.gridLayout.itemAtPosition(row, col)
                if item is not None:
                    widget = item.widget()
                    if widget is not None:
                        self.window.gridLayout.removeWidget(widget)
                        widget.deleteLater()

    def creerLignesFormulaire(self):
        self.clearFormRows()
        self.listeDesCaracteristiques = []
        for row, nom in enumerate(self.listeDesNomDeCaracteristiques):
            if nom in self.listeDesNomDeCaracteristiquesMultiple:
                caracteristique = cm.CaracteristiqueMultiple(row, nom)
            else:
                caracteristique = c.Caracteristique(row, nom)
            self.listeDesCaracteristiques.append(caracteristique)

            label = QtWidgets.QLabel(nom)
            if isinstance(caracteristique, cm.CaracteristiqueMultiple):
                field = QtWidgets.QPushButton()
                if nom == "Indexation Rameau":
                    field.clicked.connect(lambda checked, f=self: self.afficherChamps(f))
                elif nom == "Collection":
                    field.clicked.connect(lambda checked, f=self: self.afficherCollection(f))
                else:
                    field.clicked.connect(lambda checked, f=self: self.afficherAuteur(f))
            else:
                field = QtWidgets.QLineEdit()

            dot = QtWidgets.QLabel("●")
            self._setDotColor(dot, caracteristique.getProba())

            edit = QtWidgets.QLineEdit("0")
            edit.setVisible(False)

            self.window.gridLayout.addWidget(label, row, 1)
            self.window.gridLayout.addWidget(field, row, 2)
            self.window.gridLayout.addWidget(dot, row, 3)
            self.window.gridLayout.addWidget(edit, row, 4)

    def __str__(self):
        return f"Fiche: {self.getValeurParNom('Titre')} de {self.getValeurParNom('Auteur')} ({self.getValeurParNom('Annee')})"

    def demanderChampsARecalculer(self):
        dialog = QtWidgets.QDialog(self.window)
        dialog.setWindowTitle("Choisir les champs à recalculer")
        main_layout = QtWidgets.QVBoxLayout(dialog)

        label = QtWidgets.QLabel("Cochez les champs à mettre à jour :")
        main_layout.addWidget(label)

        control_layout = QtWidgets.QHBoxLayout()
        check_all_button = QtWidgets.QPushButton("Tout cocher", dialog)
        uncheck_all_button = QtWidgets.QPushButton("Tout décocher", dialog)
        control_layout.addWidget(check_all_button)
        control_layout.addWidget(uncheck_all_button)
        main_layout.addLayout(control_layout)

        grid = QtWidgets.QGridLayout()
        checkboxes = []
        cols = 3
        for index, champ in enumerate(self.CHAMPS_TXT):
            checkbox = QtWidgets.QCheckBox(champ, dialog)
            checkbox.setChecked(True)
            row = index // cols
            col = index % cols
            grid.addWidget(checkbox, row, col)
            checkboxes.append(checkbox)

        def set_all(value: bool):
            for checkbox in checkboxes:
                checkbox.setChecked(value)

        check_all_button.clicked.connect(lambda: set_all(True))
        uncheck_all_button.clicked.connect(lambda: set_all(False))

        main_layout.addLayout(grid)

        button_box = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.Ok | QtWidgets.QDialogButtonBox.Cancel,
            parent=dialog,
        )
        button_box.accepted.connect(dialog.accept)
        button_box.rejected.connect(dialog.reject)
        main_layout.addWidget(button_box)

        if dialog.exec() != QtWidgets.QDialog.Accepted:
            return None

        return {checkbox.text() for checkbox in checkboxes if checkbox.isChecked()}

    def _prompt_fields_from_ui_labels(self, labels):
        prompt_fields = set()
        for label in labels:
            for field in self.UI_TO_PROMPT_FIELDS.get(label, []):
                prompt_fields.add(field)
        return prompt_fields

    def getCaracteristiqueParNom(self, nom):
        for char in self.listeDesCaracteristiques:
            if char.isCaracteristique(nom):
                return char
        return None

    def getValeurParNom(self, nom):
        caracteristique = self.getCaracteristiqueParNom(nom)
        return caracteristique.getValeur() if caracteristique is not None else ""
    def getValeursFormulaireCollection(self):
        form = getattr(self, "formulaireCollection", None)
        if form is not None and hasattr(form, "getValeurs"):
            return form.getValeurs()
        return ""
    def getValeursDUneCaracteristiqueDansLeFichier(self,nom):
        with open(self.chemain+".txt", "r", encoding="utf-8") as f:
            for line in f:
                labelText, fieldText, proba, edit = line.strip().split("$")
                if labelText == nom:
                    return fieldText
        return ""
    @staticmethod
    def _parseProba(proba):
        """
        Convertit la confiance lue dans le .txt (format produit par
        convert_json_to_txt4.py : float sur l'échelle 0-1, ex. '0.8734',
        ou chaîne vide si aucune confiance n'a été calculée) en un entier
        0-100 utilisable par les widgets (dot / progress bar).
        """
        if proba is None or proba == "" or proba == "None":
            return 0
        try:
            valeur = float(proba)
        except ValueError:
            return 0
        # Les scores viennent en 0-1 (fmt_confidence), mais on tolère aussi
        # une valeur déjà en 0-100 (ex. ancien format, ou "100").
        if valeur <= 1:
            valeur *= 100
        return round(valeur)

    def _resetFormValues(self):
        for caracteristique in self.listeDesCaracteristiques:
            if isinstance(caracteristique, cm.CaracteristiqueMultiple):
                caracteristique.setValeur([])
            else:
                caracteristique.setValeur("")
            caracteristique.setProba(0)

        for row in range(self.window.gridLayout.rowCount()):
            for col in (2, 3, 4):
                item = self.window.gridLayout.itemAtPosition(row, col)
                if item is None:
                    continue
                widget = item.widget()
                if widget is None:
                    continue
                if col == 2:
                    if isinstance(widget, QtWidgets.QLineEdit):
                        widget.clear()
                    elif isinstance(widget, QtWidgets.QPushButton):
                        widget.setText("")
                elif col == 3 and isinstance(widget, (QtWidgets.QLabel, QtWidgets.QProgressBar)):
                    self._setDotColor(widget, 0)
                elif col == 4 and isinstance(widget, QtWidgets.QLineEdit):
                    widget.setText("0")

    def lecture(self,page):
        self._resetFormValues()
        pageL= page+".txt"
        source_path = os.path.join(get_data_dir("Doc"), pageL)
        if not os.path.exists(source_path):
            source_path = os.path.join(get_data_dir("LLMOutput"), pageL)
        with open(source_path, "r", encoding="utf-8") as f:
            for line in f:
                labelText, fieldText, proba, edit = line.strip().split("$")
                for caracteristique in self.listeDesCaracteristiques:
                    if caracteristique.isCaracteristique(labelText):
                        if caracteristique not in ["Role Auteur","Role CoAuteur","Role Auteur Secondaire"]:
                            caracteristique.setValeur(fieldText)
                            caracteristique.setProba(self._parseProba(proba))
                            fieldItem = self.window.gridLayout.itemAtPosition(caracteristique.id, 2)
                            barItem = self.window.gridLayout.itemAtPosition(caracteristique.id, 3)
                            editItem = self.window.gridLayout.itemAtPosition(caracteristique.id, 4)

                            if fieldItem is not None:
                                widget = fieldItem.widget()
                                if isinstance(widget, QtWidgets.QPushButton):
                                    widget.setText(caracteristique.getValeur())
                                else:
                                    widget.setText(fieldText)
                            if barItem is not None:
                                bar = barItem.widget()
                                if isinstance(bar, QtWidgets.QLabel):
                                    self._setDotColor(bar, caracteristique.getProba())
                            if editItem is not None:
                                editItem.widget().setText(edit)
                                if edit=="1":
                                    self.changeEdit(caracteristique.id)
                        else:
                            if fieldText=="Illustrateur":
                                caracteristique.setValeur("440")
                            elif fieldText=="Éditeur scientifique":
                                caracteristique.setValeur("340")
                            elif fieldText=="Préfacier":
                                caracteristique.setValeur("080")
                            else:
                                caracteristique.setValeur("070")
                            caracteristique.setProba(self._parseProba(0))
                            fieldItem = self.window.gridLayout.itemAtPosition(caracteristique.id, 2)
                            barItem = self.window.gridLayout.itemAtPosition(caracteristique.id, 3)
                            editItem = self.window.gridLayout.itemAtPosition(caracteristique.id, 4)

                            if fieldItem is not None:
                                widget = fieldItem.widget()
                                if isinstance(widget, QtWidgets.QPushButton):
                                    widget.setText(caracteristique.getValeur())
                                else:
                                    widget.setText(caracteristique.getValeur())
                            if barItem is not None:
                                bar = barItem.widget()
                                if isinstance(bar, QtWidgets.QLabel):
                                    self._setDotColor(bar, caracteristique.getProba())
                            if editItem is not None:
                                editItem.widget().setText(edit)
                                if edit=="1":
                                    self.changeEdit(caracteristique.id)
                if labelText == "Traducteur":
                    # Défensive : s'assurer que les indices existent et que la valeur est une liste
                    try:
                        target = self.listeDesCaracteristiques[self.INDICEAUTEURSECONDAIRE]
                    except IndexError:
                        # Créer un objet de sauvegarde minimal si la liste est trop courte
                        target = cm.CaracteristiqueMultiple(self.INDICEAUTEURSECONDAIRE, self.listeDesNomDeCaracteristiques[self.INDICEAUTEURSECONDAIRE])
                        # Étendre la liste pour garder la cohérence
                        while len(self.listeDesCaracteristiques) <= self.INDICEAUTEURSECONDAIRE:
                            self.listeDesCaracteristiques.append(c.Caracteristique(len(self.listeDesCaracteristiques), ""))
                        self.listeDesCaracteristiques[self.INDICEAUTEURSECONDAIRE] = target

                    if not isinstance(target.valeur, list):
                        target.valeur = [str(target.valeur)] if target.valeur else []
                    target.valeur.append(fieldText)

                    try:
                        role_target = self.listeDesCaracteristiques[self.INDICEROLEAUTEURSECONDAIRE]
                    except IndexError:
                        role_target = cm.CaracteristiqueMultiple(self.INDICEROLEAUTEURSECONDAIRE, self.listeDesNomDeCaracteristiques[self.INDICEROLEAUTEURSECONDAIRE])
                        while len(self.listeDesCaracteristiques) <= self.INDICEROLEAUTEURSECONDAIRE:
                            self.listeDesCaracteristiques.append(c.Caracteristique(len(self.listeDesCaracteristiques), ""))
                        self.listeDesCaracteristiques[self.INDICEROLEAUTEURSECONDAIRE] = role_target
                    if not isinstance(role_target.valeur, list):
                        role_target.valeur = [str(role_target.valeur)] if role_target.valeur else []
                    role_target.valeur.append("730")
                if labelText == "Langue":
                    self.langue = fieldText
        f.close()
        self._appliquerSeparationArticleTitre()

    def _appliquerSeparationArticleTitre(self):
        """
        Si le champ Article est vide et que le Titre commence par un article
        ("A dictionnary...", "Le voyage...", etc.), sépare l'article du reste
        du titre et met à jour à la fois le modèle et les champs affichés
        à l'écran (le split fait dans affichage() ne mettait à jour que le
        modèle, pas les QLineEdit visibles, donc rien ne changeait à l'écran).
        """
        articleChar = self.getCaracteristiqueParNom("Article")
        titreChar = self.getCaracteristiqueParNom("Titre")
        if articleChar is None or titreChar is None:
            return
        if articleChar.getValeur() != "" or titreChar.getValeur() == "":
            return

        article_detecte, titre_sans_article = self._split_article_debut_titre(titreChar.getValeur())
        if not article_detecte:
            return

        articleChar.setValeur(article_detecte)
        titreChar.setValeur(titre_sans_article)

        articleItem = self.window.gridLayout.itemAtPosition(articleChar.id, 2)
        if articleItem is not None:
            widget = articleItem.widget()
            if isinstance(widget, QtWidgets.QLineEdit):
                widget.setText(articleChar.getValeur())

        titreItem = self.window.gridLayout.itemAtPosition(titreChar.id, 2)
        if titreItem is not None:
            widget = titreItem.widget()
            if isinstance(widget, QtWidgets.QLineEdit):
                widget.setText(titreChar.getValeur())

    def changeColor(self,bar):
        value = bar.value()
        if value == 100:
            color = "cyan"
        elif value <= 30:
            color = "red"
        elif value <=50:
            color = "orange"
        elif value <= 75:
            color = "yellow"
        else:
            color = "green"
        bar.setStyleSheet("QProgressBar { border: 2px solid grey; border-radius: 5px; text-align: center; color: black;} \n QProgressBar::chunk { background-color: "+color+" ;}")


    def _setDotColor(self, widget, value):
        if value == 100:
            color = "cyan"
        elif value==0:
            color ="Transparent"
        elif value <= 30:
            color = "red"
        elif value <=50:
            color = "orange"
        elif value <= 75:
            color = "yellow"
        else:
            color = "green"
        if isinstance(widget, QtWidgets.QLabel):
            widget.setText("●")
            widget.setStyleSheet(f"color: {color}; font-size: 20px;")
        elif isinstance(widget, QtWidgets.QProgressBar):
            widget.setFormat("●")
            widget.setStyleSheet(f"QProgressBar {{ border: 2px solid grey; border-radius: 5px; text-align: center; color: {color}; font-size: 20px; }} QProgressBar::chunk {{ background-color: {color}; }}")
            widget.setValue(100)
            widget.setMaximum(100)
        

    def affichage(self):
        text = ""
        self.nettoyerCaracteristiques()

        articleR = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier(self._caractéristiqueARomanisée("Article")))
        article = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier("Article"))
        titreR = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier(self._caractéristiqueARomanisée("Titre")))
        titre = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier("Titre"))

        if article == "" and titre != "":
            article_detecte, titre_sans_article = self._split_article_debut_titre(titre)
            if article_detecte:
                article = article_detecte
                titre = titre_sans_article
                articleChar = self.getCaracteristiqueParNom("Article")
                titreChar = self.getCaracteristiqueParNom("Titre")
                if articleChar is not None:
                    articleChar.setValeur(article)
                if titreChar is not None:
                    titreChar.setValeur(titre)
            
        auteurR = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier(self._caractéristiqueARomanisée("Auteur")))
        auteur = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier("Auteur"))
        complementTitreR = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier(self._caractéristiqueARomanisée("Complement du titre")))
        complementTitre = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier("Complement du titre"))
        
        numeroVolume = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier(self._caractéristiqueARomanisée("Numero du volume")))
        villeR = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier(self._caractéristiqueARomanisée("Ville")))
        ville = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier("Ville"))

        editeurR = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier(self._caractéristiqueARomanisée("Editeur")))
        editeur = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier("Editeur"))
        annee = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier("Annee"))
        volumeR = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier(self._caractéristiqueARomanisée("Volume")))
        illustrationR = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier(self._caractéristiqueARomanisée("Illustration")))
        dimensionR = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier(self._caractéristiqueARomanisée("Dimension")))

        volume = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier("Volume"))
        illustration = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier("Illustration"))
        dimension = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier("Dimension"))

        indexationRameau =self.getCaracteristiqueParNom("Indexation Rameau")
        # Accès défensif aux caractéristiques par indice (évite IndexError en build distrib)
        def _get_valeur_safe(idx):
            try:
                obj = self.listeDesCaracteristiques[idx]
                return obj.getValeur() if hasattr(obj, "getValeur") else ""
            except Exception:
                # Retourne une valeur vide si l'indice est absent
                return ""

        premierAuteur = _get_valeur_safe(self.INDICEAUTEUR)
        coAuteur = _get_valeur_safe(self.INDICECOAUTEUR)
        fonctionAuteur = _get_valeur_safe(self.INDICEROLEAUTEUR)
        fonctionCoauteur = _get_valeur_safe(self.INDICEROLECOAUTEUR)
        auteurSecondaire = _get_valeur_safe(self.INDICEAUTEURSECONDAIRE)
        fonctionAuteurSecondaire = _get_valeur_safe(self.INDICEROLEAUTEURSECONDAIRE)
        collectiviteR = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier(self._caractéristiqueARomanisée("Nom de la Collectivite")))
        fonctionCollectiviteR = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier(self._caractéristiqueARomanisée("Fonction de la Collectivite")))
        
        collectivite = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier("Nom de la Collectivite"))
        fonctionCollectivite = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier("Fonction de la Collectivite"))
        


        mentionEditionR = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier(self._caractéristiqueARomanisée("Mention d'edition")))
        mentionEdition = self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier("Mention d'edition"))

        valeursCollection = self.getValeursFormulaireCollection()
        if valeursCollection !="":
            articleFormulaireCollection, collection, section, reference = self._extraireValeursCollection(valeursCollection)
            articleFormulaireCollection = self._majusculeEnDebutDeCaracteristique(articleFormulaireCollection)
            collection = self._majusculeEnDebutDeCaracteristique(collection)
            section = self._majusculeEnDebutDeCaracteristique(section)
            reference = self._majusculeEnDebutDeCaracteristique(reference)
        else :
            articleFormulaireCollection=""
            collection =self._majusculeEnDebutDeCaracteristique(self.getValeursDUneCaracteristiqueDansLeFichier("Collection"))
            section = ""
            reference=""

        text="008 $aAax3\n104 ##$ak$by$cy$dba$ffre\n106 ##$ar\n181 ##$P01$ctxt\n182 ##$P01$cn\n183 ##$P01$anga\n"

        if article != "" or titre != "" or auteur != "" or complementTitre != "":
            text +=self._champs200(article, titre, auteur, complementTitre, numeroVolume, coAuteur, auteurSecondaire)
        if (articleR != "" and articleR != article) or (titreR != "" and titreR != titre) or (auteurR != "" and auteurR != auteur) or (complementTitreR != "" and complementTitreR != complementTitre):
            text +=self._champs200(articleR, titreR, auteurR, complementTitreR, numeroVolume, coAuteur, auteurSecondaire)

        if mentionEdition != "":
            text += "205 ##$a" + mentionEdition + "\n"
        if mentionEditionR != "" and mentionEditionR != mentionEdition:
            text += "205 ##" + mentionEditionR + "\n"

        if ville != "" or editeur != "" or annee != "":
            text += self._formatagePourVilleEditeurAnnee(ville, editeur, annee)
            text += "\n"
        if (villeR != "" and villeR != ville) or (editeurR != "" and editeurR != editeur):
            text += self._formatagePourVilleEditeurAnnee(villeR, editeurR, annee)
            text += "\n"

        if volume != "" or illustration != "" or dimension != "":
            text += self._champs215(volume, illustration, dimension)
        
        if (volumeR != "" and volumeR != volume) or (illustrationR != "" and illustrationR != illustration) or (dimensionR != "" and dimensionR != dimension):
            text += self._champs215(volumeR, illustrationR, dimensionR)

        if collection or section:
            text += self._champs225(collection, section)
            if collection:
                text += f"410 ##$t@{self._normaliser_casse(collection)}\n"
        if reference and reference != collection:
            text += f"410 ##$t@{self._normaliser_casse(reference)}\n"
        if reference:
            text += f"410 ##$t@{reference}\n"
        if indexationRameau is not None and indexationRameau.getValeur() !="":
            text += str(indexationRameau.getValeurIndexationRameau())

        if premierAuteur !="" or fonctionAuteur !="":
            text +=self._champs700(premierAuteur, fonctionAuteur)

        if coAuteur !="" or fonctionCoauteur !="":
            text += self._champs701(coAuteur, fonctionCoauteur)

        if auteurSecondaire != "" or fonctionAuteurSecondaire != "":
            text += self._champs702(auteurSecondaire, fonctionAuteurSecondaire)

        if collectivite != "" or fonctionCollectivite != "":
            text += self._champs712(collectivite, fonctionCollectivite)
        if (collectiviteR != "" and collectiviteR != collectivite) or (fonctionCollectiviteR != "" and fonctionCollectiviteR != fonctionCollectivite):
            text += self._champs712(collectiviteR, fonctionCollectiviteR)
        #text = self._retirerLeDernierPointVigule(text)
        return text

    def _decouperMorceaux(self, *valeurs):
        morceauxParValeur = []
        for valeur in valeurs:
            if valeur is None:
                morceauxParValeur.append([])
            elif isinstance(valeur, (list, tuple, set)):
                morceauxParValeur.append([str(v).strip() for v in valeur if str(v).strip()])
            else:
                texte = str(valeur)
                morceauxParValeur.append([part.strip() for part in texte.split(";") if part.strip()])
        return morceauxParValeur

    def _extraireValeursCollection(self, valeursCollection):
        if not valeursCollection:
            return "", "", "", ""
        parties = [part.strip() for part in str(valeursCollection).split("|")]
        while len(parties) < 4:
            parties.append("")
        return parties[0], parties[1], parties[2], parties[3]

    def _champs712(self, collectivite, fonctionCollectivite):
        collectivite_morceaux, fonction_morceaux = self._decouperMorceaux(collectivite, fonctionCollectivite)
        resultats = []
        max_len = max([len(collectivite_morceaux), len(fonction_morceaux), 0])
        for i in range(max_len):
            text = "712 "
            if i < len(collectivite_morceaux):
                if collectivite_morceaux[i] != "":
                    text += ("02$3" + str(collectivite_morceaux[i]))
            if i < len(fonction_morceaux):
                if fonction_morceaux[i] != "":
                    text += ("$4" + str(fonction_morceaux[i]))
            if text != "712 ":
                resultats.append(text)
        return "\n".join(resultats)+"\n"

    def _champs702(self, auteurSecondaire, fonctionAuteurSecondaire):
        auteurSecondaireMorceaux, fonctionMorceaux = self._decouperMorceaux(auteurSecondaire, fonctionAuteurSecondaire)
        resultats = []
        max_len = max([len(auteurSecondaireMorceaux), len(fonctionMorceaux), 0])
        for i in range(max_len):
            text = "702 "
            if i < len(auteurSecondaireMorceaux):
                if auteurSecondaireMorceaux[i] != "":
                    nomAuteurSecondaireMorceaux=auteurSecondaireMorceaux[i].split(" ")
                    text += ("#1$a" + self._majusculeEnDebutDeCaracteristique(str(nomAuteurSecondaireMorceaux[0])))
                    text += ("$b" + " ".join(self._majusculeEnDebutDeCaracteristique(nomAuteurSecondaireMorceaux[1:])))
            if i < len(fonctionMorceaux) :
                if fonctionMorceaux[i] != "":
                    text += ("$4" + str(fonctionMorceaux[i]))
            else:
                text += ("$4070")
            if text != "702 ":
                resultats.append(text)
        return "\n".join(resultats)+"\n"
    
    def _champs701(self, coAuteur, fonctionCoauteur):
        coAuteurMorceaux, fonctionMorceaux = self._decouperMorceaux(coAuteur, fonctionCoauteur)
        resultats = []
        max_len = max([len(coAuteurMorceaux), len(fonctionMorceaux), 0])
        for i in range(max_len):
            text = "701 "
            if i < len(coAuteurMorceaux):
                if coAuteurMorceaux[i] != "":
                    nomCoAuteurMorceaux=coAuteurMorceaux[i].split(" ")
                    text += ("#1$a" + self._majusculeEnDebutDeCaracteristique(str(nomCoAuteurMorceaux[0])))
                    text += ("$b" + " ".join(self._majusculeEnDebutDeCaracteristique(nomCoAuteurMorceaux[1:])))
            #todo: solution tmp pour que la fonction du co-auteur 
            if i < len(fonctionMorceaux): 
                if fonctionMorceaux[i] != "":
                    text += ("$4" + str(fonctionMorceaux[i]))
            else:
                text += ("$4070")
            if text != "701 ":
                resultats.append(text)
        return "\n".join(resultats)+"\n"

    def _champs700(self, premierAuteur, fonctionAuteur):
        PREFIXES_NOM = {"le", "la", "les", "the", "mc", "de", "des"}
        premierAuteurMorceaux, fonctionMorceaux = self._decouperMorceaux(premierAuteur, fonctionAuteur)
        resultats = []
        max_len = max(len(premierAuteurMorceaux), len(fonctionMorceaux), 0)
        for i in range(max_len):
            text = "700 "
            if i < len(premierAuteurMorceaux) and premierAuteurMorceaux[i] != "":
                mots = premierAuteurMorceaux[i].split()
                if not mots:
                    partie_a = ""
                    partie_b = ""
                else:
                    premier = mots[0].casefold()
                    
                    if premier in PREFIXES_NOM and len(mots) > 1:
                        partie_a = " ".join(mots[:2])
                        partie_b = " ".join(mots[2:])
                    else:
                        partie_a = mots[0]
                        partie_b = " ".join(mots[1:])
                text += "#1$a" + str(
                    self._majusculeEnDebutDeCaracteristique(partie_a)
                )
                if partie_b:
                    text += "$b" + str(
                        self._majusculeEnDebutDeCaracteristique(partie_b)
                    )
            if i < len(fonctionMorceaux) and fonctionMorceaux[i] != "":
                text += "$4" + str(fonctionMorceaux[i])
            else:
                text += "$4070"
            if text != "700 ":
                resultats.append(text)
        return "\n".join(resultats) + "\n"
    
    def _normaliser_casse(self, text):
        if text is None:
            return ""
        if isinstance(text, (list, tuple)):
            return [self._normaliser_casse(v) for v in text]
        text = str(text).strip()
        if not text:
            return ""
        lettres = [c for c in text if c.isalpha()]
        if lettres and all(c.isupper() for c in lettres):
            text = text.lower()
        return text.title()

    def _split_article_debut_titre(self, titre):
        if titre is None:
            return "", ""
        titre = str(titre).strip()
        if not titre:
            return "", ""

        motif = r"^(L['’]|Les|Le|La|The|Une|Un|Della|Delle|Dell|Degli|Dei|Des|Der|Die|Das|Einer|Einem|Einen|Eine|Ein|Del|Du|De|Los|Las|El|Gli|Lo|Il|All|Al|A|An|I)\b\s*"
        match = re.match(motif, titre, flags=re.IGNORECASE)
        if not match:
            return "", self._normaliser_casse(titre)

        article = self._normaliser_casse(match.group(0).strip())
        reste = titre[match.end():].strip()
        if not reste:
            return article, ""
        return article, self._normaliser_casse(reste)

    def _champs225(self, collection, section):
        collection_morceaux, section_morceaux = self._decouperMorceaux(collection, section)
        resultats = []
        max_len = max([len(collection_morceaux), len(section_morceaux), 0])
        for i in range(max_len):
            text = "225 2#"
            if i < len(collection_morceaux) and collection_morceaux[i] != "":
                article, titre = self._split_article_debut_titre(
                collection_morceaux[i])
            titre = self._normaliser_casse(titre)
            if article:
                text += f"$a{self._normaliser_casse(article)}  @{titre}"
            else:
                text += f"$a@{titre}"
            if i < len(section_morceaux) and section_morceaux[i] != "":
                text += f"$i{self._normaliser_casse(section_morceaux[i])}"
            if text != "225 2#":
                resultats.append(text)
        return "\n".join(resultats)+"\n"

    def _champs215(self, volume, illustration, dimension):
        volume_morceaux, illustration_morceaux, dimension_morceaux = self._decouperMorceaux(volume, illustration, dimension)
        resultats = []
        max_len = max([len(volume_morceaux), len(illustration_morceaux), len(dimension_morceaux), 0])
        for i in range(max_len):
            text = "215 ##"
            if i < len(volume_morceaux) and volume_morceaux[i] != "":
                text += ("$a" + str(volume_morceaux[i]))
            if i < len(illustration_morceaux) and illustration_morceaux[i] != "":
                text += ("$c" + str(illustration_morceaux[i]))
            if i < len(dimension_morceaux) and dimension_morceaux[i] != "":
                text += ("$d" + str(dimension_morceaux[i]))
            if text != "215 ##":
                resultats.append(text)
        return "\n".join(resultats)+"\n"

    def _champs200(self, article, titre, auteur, complementTitre, numeroVolume, coAuteur, auteurSecondaire):
        article_morceaux, titre_morceaux, auteur_morceaux, complement_morceaux, numero_volume_morceaux, co_auteur_morceaux, auteur_secondaire_morceaux = self._decouperMorceaux(article, titre, auteur, complementTitre, numeroVolume, coAuteur, auteurSecondaire)
        resultats = []
        # Le nombre de lignes 200 est fixé uniquement par les champs de
        # l'œuvre (article, titre, complément, volume). Les champs
        # d'auteurs ne doivent pas créer de lignes supplémentaires :
        # les morceaux « Auteur » supplémentaires séparés par ";" (rôles
        # type "Secretario : X") deviennent des $g sur la 1re ligne, et
        # les morceaux « Auteur Secondaire » alimentent uniquement les 702.
        max_len = max([len(article_morceaux), len(titre_morceaux), len(complement_morceaux), len(numero_volume_morceaux), 0])
        mode_oeuvres = max_len > 1
        for i in range(max_len):
            article_val = article_morceaux[i] if i < len(article_morceaux) else ""
            titre_val = titre_morceaux[i] if i < len(titre_morceaux) else ""
            auteur_val = auteur_morceaux[i] if i < len(auteur_morceaux) else ""
            complement_val = complement_morceaux[i] if i < len(complement_morceaux) else ""
            numero_volume_val = numero_volume_morceaux[i] if i < len(numero_volume_morceaux) else ""
            co_auteur_val = co_auteur_morceaux[i] if i < len(co_auteur_morceaux) else ""
            auteur_secondaire_val = auteur_secondaire_morceaux[i] if i < len(auteur_secondaire_morceaux) else ""

            article_extrait, titre_sans_article = self._split_article_debut_titre(titre_val)
            if article_val == "" and article_extrait:
                article_val = article_extrait
            if titre_sans_article:
                titre_val = titre_sans_article

            article_val = self._normaliser_casse(article_val)
            titre_val = self._normaliser_casse(titre_val)
            auteur_val = self._normaliser_casse(auteur_val)
            complement_val = self._normaliser_casse(complement_val)
            numero_volume_val = self._normaliser_casse(numero_volume_val)
            co_auteur_val = self._normaliser_casse(co_auteur_val)
            auteur_secondaire_val = self._normaliser_casse(auteur_secondaire_val)

            # Ignore les morceaux entièrement vides. Le co-auteur ($f) et
            # le sous-auteur ($g) seuls ne font pas créer une ligne 200 :
            # ils sont déjà portés dans la ligne de l'œuvre (séparés par
            # des virgules), et une ligne où seul l'un d'eux serait non
            # vide produirait un "200 1#$a@" vide.
            if not any((
            article_val,
            titre_val,
            complement_val,
            auteur_val,
            numero_volume_val,)):
                continue
        

            text = "200 "
            if article_val != "":
                text += ("1#$a" + str(article_val) + " @" + str(titre_val))
            else:
                text += ("1#$a@" + str(titre_val))

            if complement_val != "":
                complements = [c.strip() for c in complement_val.split(";") if c.strip()]
                for complement in complements:
                    text += "$e" + complement

            if auteur_val != "":
                # Tous les co-auteurs entrent dans le $f : le morceau
                # courant en mode œuvres multiples, tous les morceaux du
                # champ « Co-Auteur » sinon (séparés par ";" ou "," au
                # formulaire).
                co_liste = ([co_auteur_val] if mode_oeuvres
                            else [c for c in co_auteur_morceaux if c])
                auteurs = [str(auteur_val)]
                for c in co_liste:
                    if c and c not in auteurs:
                        auteurs.append(str(c))
                # Dédoublonne les noms du $f (ordre conservé) : la liste des
                # co-auteurs (extraction LLM) peut répéter le premier
                # co-auteur à la fin, alors que les 701 ne le portent
                # qu'une fois.
                noms = [n.strip() for n in ",".join(auteurs).split(",") if n.strip()]
                noms_vus = set()
                noms_uniques = []
                for nom in noms:
                    cle = nom.casefold()
                    if cle not in noms_vus:
                        noms_vus.add(cle)
                        noms_uniques.append(nom)
                text += "$f" + ",".join(noms_uniques)
                if mode_oeuvres:
                    # Œuvres multiples : sous-auteur de l'œuvre courante.
                    if auteur_secondaire_val:
                        text += "$g" + str(auteur_secondaire_val)
                else:
                    # 1 œuvre : les morceaux du champ « Auteur » au-delà du
                    # 1er (rôles séparés par ";", ex. "Secretario : Ulises
                    # Isola") ne créent pas de ligne 200 : chacun devient
                    # un $g ; les personnes séparées par "," au sein d'un
                    # morceau restent groupées dans le même $g. Le champ
                    # « Auteur Secondaire » n'alimente que les 702.
                    for g in auteur_morceaux[1:]:
                        text += "$g" + self._normaliser_casse(g)
            if numero_volume_val != "":
                text += ("$h" + str(numero_volume_val))
            resultats.append(text)
        return "\n".join(resultats)+ ("\n" if resultats else "")
                

    def _majusculeEnDebutDeCaracteristique(self, text):
        if text is None:
            return ""
        if isinstance(text, list):
            return [self._majusculeEnDebutDeCaracteristique(v) for v in text]
        if isinstance(text, tuple):
            return tuple(self._majusculeEnDebutDeCaracteristique(v) for v in text)
        text = str(text).strip()
        if not text:
            return ""
        lettres = [c for c in text if c.isalpha()]
        if lettres and all(c.isupper() for c in lettres):
            text = text.lower()
        return text.title()


    def _retirerLeDernierPointVigule(self,text):
        while text.endswith("\n") or text.endswith(" "):
            text = text[:-1]
        if text.endswith(";"):
            return text[:-1]
        return text
    

    def _formatagePourVilleEditeurAnnee(self,ville,editeur,annee):
        ville = [v.strip() for v in ville.split(";") if v.strip()]
        editeurs = [e.strip() for e in re.split(r"\bet\b", editeur, flags=re.IGNORECASE) if e.strip()]
        annee = [a.strip() for a in annee.split(",") if a.strip()]
        text = "214 #0"
        if ville:
            text += "$a" + "$a".join(ville)
        for e in editeurs:
            text += " $c" + e
        if annee:
            text += "$d" + annee[0]
        return text


    def ecriture(self):
        self.sauvgarde()
        self.exportation()

    def sauvgarde(self):
        chemaintmp = self.chemain + ".txt"
        os.makedirs(os.path.dirname(chemaintmp), exist_ok=True)

        lignes_existantes = []
        labels_existants = set()

        if os.path.exists(chemaintmp):
            with open(chemaintmp, "r", encoding="utf-8") as f:
                for ligne in f:
                    ligne = ligne.rstrip("\n")
                    if not ligne:
                        continue
                    label = ligne.split("$", 1)[0]
                    lignes_existantes.append(ligne)
                    labels_existants.add(label)

        labels_a_mettre_a_jour = set()
        lignes_a_ecrire = []
        for i in self.listeDesCaracteristiques:
            label_item = self.window.gridLayout.itemAtPosition(i.id, 1)
            if label_item is None or label_item.widget() is None:
                continue

            label = label_item.widget().text()
            texte = i.getValeur()
            proba = i.getProba()
            edit = self.window.gridLayout.itemAtPosition(i.id, 4).widget().text()
            labels_a_mettre_a_jour.add(label)
            lignes_a_ecrire.append((label, f"{label}${texte}${proba}${edit}"))

        with open(chemaintmp, "w", encoding="utf-8") as f:
            lignes_deja_remplacees = set()

            for ligne in lignes_existantes:
                label = ligne.split("$", 1)[0]
                if label in labels_a_mettre_a_jour:
                    for label_courant, nouvelle_ligne in lignes_a_ecrire:
                        if label_courant == label:
                            f.write(nouvelle_ligne + "\n")
                            lignes_deja_remplacees.add(label)
                            break
                else:
                    f.write(ligne + "\n")

            for label, nouvelle_ligne in lignes_a_ecrire:
                if label not in lignes_deja_remplacees:
                    f.write(nouvelle_ligne + "\n")

    def exportation(self):
        chemain=os.path.join(get_data_dir("Sortie"), str(self.nomDuFichier))
        chemain+=".txt"
        os.makedirs(os.path.dirname(chemain), exist_ok=True)
        with open(chemain,"w", encoding="utf-8") as f:
            f.write(self.affichage())

    def _resolve_image_path(self):
        for scan_dir in self.scan_directories:
            for extension in [".png", ".jpg", ".jpeg", ".bmp", ".tiff"]:
                candidate = os.path.join(scan_dir, self.nomDuFichier + extension)
                if os.path.exists(candidate):
                    return candidate
        return None

    def setImage(self):
        image_path = self._resolve_image_path()
        if image_path is not None:
            image = QtGui.QImage(image_path)
        else:
            image = QtGui.QImage(os.path.join(get_resource_dir(), "Image", "PasDImage.png"))
        scene = QtWidgets.QGraphicsScene()
        # Pleine résolution (pas de réduction 1/4 fixe) : le zoom accède
        # aux pixels d'origine au lieu d'interpoler un pixmap déjà
        # sous-échantillonné.
        pixmap = QtGui.QPixmap.fromImage(image)
        item = QtWidgets.QGraphicsPixmapItem(pixmap)
        scene.addItem(item)
        scene.setSceneRect(pixmap.rect())
        view = self.window.graphicsView
        view.resetTransform()
        view.setTransformationAnchor(QtWidgets.QGraphicsView.AnchorUnderMouse)
        view.setScene(scene)
        if pixmap.isNull():
            return
        # setImage() est appelé dans __init__, avant que la fenêtre soit
        # affichée (showMaximized dans main.py) : le viewport n'a encore
        # pas de taille. On adapte la vue s'il en a une, puis on réadapte
        # après le show, au premier passage dans la boucle d'événements.
        def _adapter_vue():
            if view.viewport().width() > 0 and view.viewport().height() > 0:
                view.fitInView(scene.sceneRect(), QtCore.Qt.KeepAspectRatio)
        _adapter_vue()
        QtCore.QTimer.singleShot(0, _adapter_vue)
        
    def zoom(self, factor):
        view = self.window.graphicsView
        view.scale(factor, factor)   

    def resetZoom(self):
        view = self.window.graphicsView
        view.resetTransform()
        # Revenir à la vue « ajustée » (équivalent de l'ancien affichage
        # par défaut) plutôt qu'à 1:1 sur la résolution native.
        scene = view.scene()
        if scene is not None and scene.items():
            view.fitInView(scene.sceneRect(), QtCore.Qt.KeepAspectRatio)

    def actualiserValeur(self):
        for i in self.listeDesCaracteristiques:
            fieldItem = self.window.gridLayout.itemAtPosition((i.id), 2)
            if fieldItem is not None:
                if fieldItem.widget().text() != i.getValeur():
                    i.setValeur(fieldItem.widget().text())
                    return i.id

    def changeEdit(self,i):
        if i is not None:
            if self.window.gridLayout.itemAtPosition(i,4).widget().text()!="1":
                self.window.gridLayout.itemAtPosition(i,4).widget().setText("1")
                barWidget = self.window.gridLayout.itemAtPosition(i,3).widget()
                if isinstance(barWidget, QtWidgets.QLabel):
                    barWidget.setText("✓")
                    barWidget.setStyleSheet("color: cyan; font-size: 20px;")
                elif isinstance(barWidget, QtWidgets.QProgressBar):
                    barWidget.setFormat("✓")
                    barWidget.setStyleSheet("QProgressBar { border: 2px solid grey; border-radius: 5px; text-align: center; color: cyan; font-size: 20px; } QProgressBar::chunk { background-color: green; }")
                    barWidget.setValue(100)
                    barWidget.setMaximum(100)
                # Find the characteristic and set proba
                for char in self.listeDesCaracteristiques:
                    if char.id == i:
                        char.setProba(100)
                        break
                self.calculeDeLaBareCentrale()
            #utliser pour l'initialisation de la fiche, pour mettre les edits à 1 et les barres à ✓
            else:
                barWidget = self.window.gridLayout.itemAtPosition(i,3).widget()
                if isinstance(barWidget, QtWidgets.QLabel):
                    barWidget.setText("✓")
                    barWidget.setStyleSheet("color: cyan; font-size: 20px;")
        
    def updateButtons(self):
        for i in self.listeDesCaracteristiques:
            if isinstance(i, cm.CaracteristiqueMultiple):
                item = self.window.gridLayout.itemAtPosition(i.id, 2)
                if item:
                    widget = item.widget()
                    if isinstance(widget, QtWidgets.QPushButton):
                        widget.setText(i.getValeur())

    def calculeDeLaBareCentrale(self):
        total = sum(i.getProba() for i in self.listeDesCaracteristiques)
        average = total / len(self.listeDesCaracteristiques) if self.listeDesCaracteristiques else 0
        self.window.BarCentrale.setValue(average)
        self.changeColor(self.window.BarCentrale)

    def nettoyerCaracteristiques(self):
        for caracteristique in self.listeDesCaracteristiques:
            if isinstance(caracteristique, cm.CaracteristiqueMultiple):
                if caracteristique.valeur:
                    caracteristique.setValeur(caracteristique.valeur)
            else:
                if isinstance(caracteristique.valeur, (list, tuple, set)):
                    caracteristique.setValeur(caracteristique.valeur)
                elif isinstance(caracteristique.valeur, str):
                    caracteristique.setValeur(caracteristique.valeur.strip())
        self.updateButtons()
        for caracteristique in self.listeDesCaracteristiques:
            fieldItem = self.window.gridLayout.itemAtPosition(caracteristique.id, 2)
            if fieldItem is not None:
                widget = fieldItem.widget()
                valeur = caracteristique.getValeur()
                if isinstance(widget, QtWidgets.QLineEdit):
                    widget.setText(valeur)
                elif isinstance(widget, QtWidgets.QPushButton):
                    widget.setText(valeur)

    def extrationDesDonnéeDuTitreDuFichier(self):
        # Extraction de la Dimension et du volume à partir du nom du fichier
        nomDuFichier = os.path.basename(self.nomDuFichier)
        nomSansExtention = os.path.splitext(nomDuFichier)[0]
        parts = nomSansExtention.split('#')
        if len(parts) == 2: # Normalement inutile, mais on le laisse en cas d'érreur lors de la saisie du nom du fichier
            dimension = parts[1]
            #ajout des espace entre le nombre de cm et "cm"
            dimension=dimension[:len(dimension)-2]+" "+dimension[len(dimension)-2:]
            self.getCaracteristiqueParNom("Dimension").setValeur(dimension)
            # Mettre à jour les widgets correspondants
            DimensionWidget = self.window.gridLayout.itemAtPosition(self.getCaracteristiqueParNom("Dimension").id, 2).widget()
            if isinstance(DimensionWidget, QtWidgets.QLineEdit):
                DimensionWidget.setText(dimension)
            self.changeEdit(self.getCaracteristiqueParNom("Dimension").id)
            
        elif len(parts) >= 3:
            dimension = parts[1]
            volume = parts[2]
            #ajout des espace entre le nombre de cm et "cm"
            dimension=dimension[:len(dimension)-2]+" "+dimension[len(dimension)-2:]
            #ajout de l'espace entre le nombre de page et "pages"
            if len(volume)==5:
                volume=volume[:1]+" "+volume[1:]
            else:
                volume=volume[:len(volume)-5]+" "+volume[len(volume)-5:]
            self.getCaracteristiqueParNom("Dimension").setValeur(dimension)
            self.getCaracteristiqueParNom("Volume").setValeur(volume)
            # Mettre à jour les widgets correspondants
            DimensionWidget = self.window.gridLayout.itemAtPosition(self.getCaracteristiqueParNom("Dimension").id, 2).widget()
            volumeWidget = self.window.gridLayout.itemAtPosition(self.getCaracteristiqueParNom("Volume").id, 2).widget()
            if isinstance(DimensionWidget, QtWidgets.QLineEdit):
                DimensionWidget.setText(dimension)
                self.changeEdit(self.getCaracteristiqueParNom("Dimension").id)
            if isinstance(volumeWidget, QtWidgets.QLineEdit):
                volumeWidget.setText(volume)
                self.changeEdit(self.getCaracteristiqueParNom("Volume").id)

    def ajoutTitreDeLaFenetre(self):
        self.window.setWindowTitle(self.nomDuFichier)
        self.window.BoutonTitre.setText(self.nomDuFichier)
    
    def copieFileName(self):
        clipboard = QtWidgets.QApplication.clipboard()
        clipboard.setText(self.nomDuFichier)

    def _caractéristiqueARomanisée(self, Caractéristique):
        if Caractéristique is None:
            return ""
        if self._langueARomanisée():
            if self._besoinDeRomanisée(Caractéristique):
                return self._RomaniséOuRomanisée(Caractéristique)
        return Caractéristique
    def _RomaniséOuRomanisée(self,Caractéristique):
        if Caractéristique+" Romanisé" in getListeRomanisé():
            return Caractéristique+" Romanisé"
        else:
            return Caractéristique+" Romanisée"
    def _langueARomanisée(self):
        return self.langue in getlangueNonRomaine()

    def _besoinDeRomanisée(self,Caractéristique):
        return Caractéristique in getCaracéristiquesARomanisée()

    def _resolveCurrentImagePath(self):
        return self._resolve_image_path()

    def lectureSelectiveParProba(self, page, champs_a_recalculer=None):
        """
        Charge les nouvelles valeurs mais ne met à jour un champ que si 
        le degré de certitude (proba) est PLUS ÉLEVÉ que la valeur actuelle.
        Préserve les éditions manuelles (edit="1").
        """
        
        # Sauvegarder les probas actuelles
        old_probas = {}
        for char in self.listeDesCaracteristiques:
            old_probas[char.nom if hasattr(char, 'nom') else self.listeDesNomDeCaracteristiques[char.id]] = char.getProba()
        
        pageL = page + ".txt"
        source_path = os.path.join(get_data_dir("Doc"), pageL)
        if not os.path.exists(source_path):
            source_path = os.path.join(get_data_dir("LLMOutput"), pageL)
        
        with open(source_path, "r", encoding="utf-8") as f:
            for line in f:
                labelText, fieldText, proba_str, edit = line.strip().split("$")
                if champs_a_recalculer is not None and labelText not in champs_a_recalculer:
                    continue
                new_proba = self._parseProba(proba_str)
                
                for caracteristique in self.listeDesCaracteristiques:
                    if caracteristique.isCaracteristique(labelText):
                        old_proba = caracteristique.getProba()
                        
                        # Ne mettre à jour que si la nouvelle proba est PLUS ÉLEVÉE
                        # ou si le champ est explicitement sélectionné pour recalcul.
                        edit_status = self.window.gridLayout.itemAtPosition(caracteristique.id, 4).widget().text() if self.window.gridLayout.itemAtPosition(caracteristique.id, 4) else "0"
                        should_override_edit = labelText in (champs_a_recalculer or [])
                        
                        if should_override_edit or (new_proba > old_proba and edit_status != "1"):
                            # Mettre à jour le champ demandé, même si l'ancienne valeur a été marquée manuellement.
                            caracteristique.setValeur(fieldText)
                            caracteristique.setProba(new_proba)
                            
                            fieldItem = self.window.gridLayout.itemAtPosition(caracteristique.id, 2)
                            barItem = self.window.gridLayout.itemAtPosition(caracteristique.id, 3)
                            
                            if fieldItem is not None:
                                widget = fieldItem.widget()
                                if isinstance(widget, QtWidgets.QPushButton):
                                    widget.setText(caracteristique.getValeur())
                                else:
                                    widget.setText(fieldText)
                            if barItem is not None:
                                bar = barItem.widget()
                                if isinstance(bar, QtWidgets.QLabel):
                                    self._setDotColor(bar, new_proba)
                        
                        # Préserver le statut d'édition manuelle
                        editItem = self.window.gridLayout.itemAtPosition(caracteristique.id, 4)
                        if editItem is not None:
                            editItem.widget().setText(edit)
                        break
        
        f.close()
    
    def Regenerer(self):
        api_key = getCodeConnexionAPI()
        ok, message = validate_api_key(api_key)
        if not ok:
            QtWidgets.QMessageBox.critical(
                self.window,
                "Clé API manquante",
                message,
            )
            return

        image_path = self._resolveCurrentImagePath()
        if image_path is None:
            QtWidgets.QMessageBox.critical(
                self.window,
                "Image introuvable",
                "Impossible de trouver l’image courante à analyser.",
            )
            return

        selected_labels = self.demanderChampsARecalculer()
        if selected_labels is None:
            return
        if not selected_labels:
            QtWidgets.QMessageBox.information(
                self.window,
                "Aucun champ sélectionné",
                "Aucun champ n'a été coché. Opération annulée.",
            )
            return

        prompt_fields = self._prompt_fields_from_ui_labels(selected_labels)
        print(f"Champs sélectionnés pour le recalculage : {selected_labels}")
        print(f"Champs API correspondants : {prompt_fields}")

        self.window.setEnabled(False)
        QtWidgets.QApplication.setOverrideCursor(QtCore.Qt.WaitCursor)
        try:
            # Utilise le consensus avec deux modèles vision (Gemma + Qwen) + arbitrage
            process_single_image_consensus(
                image_path,
                api_key,
                model_a="gemma-4-31b",
                model_b="qwen-3.8-27b",
                text_model="mistral-small-4-119b",
                force=True,
            )
        except Exception as exc:
            QtWidgets.QApplication.restoreOverrideCursor()
            self.window.setEnabled(True)
            QtWidgets.QMessageBox.critical(
                self.window,
                "Échec de la régénération",
                f"La régénération a échoué : {exc}",
            )
            return
        finally:
            if self.window.isEnabled() is False:
                self.window.setEnabled(True)
                QtWidgets.QApplication.restoreOverrideCursor()

        # Charger les nouvelles valeurs uniquement si la proba est plus élevée
        self.lectureSelectiveParProba(self.chemain, champs_a_recalculer=selected_labels)
        self.calculeDeLaBareCentrale()
        self.setImage()
        self.ajoutTitreDeLaFenetre()
        self.updateButtons()
        QtWidgets.QMessageBox.information(
            self.window,
            "Régénération terminée",
            "Le modèle a été relancé. Seuls les champs avec une certitude plus élevée ont été mis à jour.",
        )
    
def getCaracéristiquesARomanisée():
    return ["Titre","Complement du titre","Auteur","Numero du volume","Collection","Ville","Editeur","Mention d'edition","Illustration"]
def getlangueNonRomaine():
    return ["russe","japonais","coréen","chinois","grec","arabe"]
def getListeDesNomDeCaracteristiquesMultiple():
    return ["Indexation Rameau","Premier Auteur","Role Auteur","Co-Auteur","Role CoAuteur","Auteur Secondaire","Role Auteur Secondaire"]
def getListeDesNomsDeCaracterisitiques():
    return ["Article","Titre","Complement du titre","Auteur","Numero du volume","Collection","Ville","Editeur","Mention d'edition","Annee","Volume","Illustration","Dimension","Indexation Rameau","Premier Auteur","Co-Auteur","Role Auteur","Role CoAuteur","Auteur Secondaire","Role Auteur Secondaire","Nom de la Collectivite","Role de la Collectivite"]
def getListeRomanisé():
    return ["Titre Romanisé","Complement du titre Romanisé","Auteur Romanisé","Numero du volume Romanisé","Collection Romanisée","Ville Romanisée","Editeur Romanisé","Mention d'edition Romanisée","Illustration Romanisée"]
