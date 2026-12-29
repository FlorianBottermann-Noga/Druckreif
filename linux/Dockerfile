# Das Bau-Bild fuer das Linux-Programm: das Referenzbild plus PyInstaller.
# So bringt das Programm genau die Bibliotheken und Schriften mit, an denen
# sich auch der Satz unter Windows messen muss.
FROM druckreif:referenz
USER root
RUN apt-get update && apt-get install -y --no-install-recommends binutils && rm -rf /var/lib/apt/lists/*
WORKDIR /bau
COPY requirements.txt requirements-programm.txt ./
RUN pip install -r requirements-programm.txt
