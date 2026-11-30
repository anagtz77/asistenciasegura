# run.py  🔒  Punto de arranque de la aplicación.
# En tu compu:   python run.py
# En Render:     gunicorn run:app
from app import create_app
 
app = create_app()
 
if __name__ == "__main__":
    # host="0.0.0.0": escucha en la red local, para que el ESP32 alcance la laptop
    app.run(debug=app.config["MODO_DESARROLLO"], host="0.0.0.0", port=5000)
