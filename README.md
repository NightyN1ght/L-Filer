<details>
  <summary><h1>Branch info:</h1></summary>
  Cette branche sert de point de sauvegarde pour le projet, la premiere version fonctionelle de l'appli.

  ## Comment lancer le programe:
  
  ### Linux:
  
  ```bash
  sudo pacman -S --needed git python
  cd ~/Documents/Project
  git clone --branch Phase_test https://github.com/nath89-52/L-Filer.git L-Filer-phase-test
  cd L-Filer-phase-test
  python -m venv .venv
  source .venv/bin/activate.fish
  pip install -e ".[dev]"
  pytest
  python -m l_filer
  ```
  En bash ou zsh, remplace l'activation par source .venv/bin/activate. Le dossier doit être sur le disk system, pas sur le disque externe, sinon le venv échoue à cause des liens symboliques.
  
  ### Windows
  
  ```powershell
  winget install Python.Python.3.12
  winget install Git.Git
  ```
  
  Ferme et rouvre PowerShell, puis :
  
  ```powershell
  cd $HOME\Documents
  git clone --branch Phase_test https://github.com/nath89-52/L-Filer.git L-Filer-phase-test
  cd L-Filer-phase-test
  py -m venv .venv
  Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
  .venv\Scripts\activate
  pip install -e ".[dev]"
  pytest
  python -m l_filer
  ```
  
  `Set-ExecutionPolicy` n'est à faire qu'une fois par machine. Le prompt doit afficher `(.venv)` après l'activation.
</details>   

# L-Filer
Une boîte à outils modulaire et accessible aux débutants, conçue pour ajouter, créer et retirer des fonctionnalités à la carte (organisation, doublons, backup…).
