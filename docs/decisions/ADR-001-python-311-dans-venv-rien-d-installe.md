# ADR-001 — Python 3.11 dans .venv, rien d'installé sur la machine

**Statut** : acceptée, décembre 2026

## Contexte

Ray et SPADE ne suivent pas toujours les dernières versions de Python, et l'étudiant a demandé une installation limitée au projet (plus Docker).

## Décision

Environnement virtuel `.venv` en Python 3.11, `node_modules` dans `frontend/`, serveur XMPP dans un conteneur Docker. GNU Make n'existe pas sous Windows : `make.bat` et `Makefile` appellent tous deux `tools/tasks.py`.

## Conséquences

Supprimer le dossier du projet supprime tout. Les commandes sont les mêmes sous Windows, Linux et macOS.

## Alternative écartée

Installer Make et Python globalement : refusé, cela modifie la machine.
