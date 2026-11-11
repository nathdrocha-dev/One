from pathlib import Path
import slint

arquivo = Path("frontend/app-window.slint").resolve()

try:
    ui = slint.load_file(str(arquivo))
    app = ui.MainWindow()

    print("Interface carregada com sucesso!")
    print([
        nome
        for nome in dir(app)
        if "assistant" in nome.lower() or "start" in nome.lower()
    ])

except slint.CompileError as erro:
    print("Falha ao compilar a interface:")

    for diagnostico in erro.args[1]:
        print(diagnostico)