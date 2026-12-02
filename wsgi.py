import importlib.util
import os

# Load app.py directly to avoid name collision with the app/ package.
base_dir = os.path.dirname(os.path.abspath(__file__))
app_path = os.path.join(base_dir, "app.py")
spec = importlib.util.spec_from_file_location("animal_luz_app", app_path)
app_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app_module)
app = app_module.app

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000, debug=True)
