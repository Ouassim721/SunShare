# Image LaTeX du rapport expliqué : TeX Live, plus les paquets de style-rapport.sty absents de « medium ».
# Construite et lancée par tools/make_explained_report.py ; rien n'est installé sur la machine.
FROM texlive/texlive:latest-medium
RUN tlmgr update --self && tlmgr install csquotes environ listingsutf8 pdfcol tcolorbox tikzfill titlesec trimspaces
