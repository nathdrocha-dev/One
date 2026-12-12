from pathlib import Path

import slint


arquivo = Path(__file__).resolve().parent / "frontend" / "app-window.slint"

try:
    ui = slint.load_file(str(arquivo))
    app = ui.MainWindow()

    expected_properties = {
        "assistant_listening",
        "assistant_ready",
        "assistant_processing",
        "assistant_speaking",
        "assistant_sleeping",
        "assistant_error",
        "assistant_status",
        "assistant_error_message",
        "assistant_transcript",
        "assistant_command",
        "assistant_result",
        "low_power",
        "start_program",
    }
    available_properties = set(dir(app))
    missing_properties = expected_properties - available_properties
    if missing_properties:
        raise RuntimeError(
            "Propriedades ausentes na interface: "
            + ", ".join(sorted(missing_properties))
        )

    app.assistant_status = "Diagnostic status"
    app.assistant_processing = True
    app.assistant_speaking = True
    app.assistant_error = True
    app.assistant_transcript = "diagnostic transcript"
    app.low_power = True

    if app.assistant_status != "Diagnostic status":
        raise RuntimeError("A propriedade assistant_status não foi atualizada")
    if not app.assistant_processing or not app.assistant_speaking:
        raise RuntimeError("Os estados visuais não foram atualizados")
    if not app.assistant_error:
        raise RuntimeError("O estado de erro não foi atualizado")
    if app.assistant_transcript != "diagnostic transcript":
        raise RuntimeError("A transcrição não foi atualizada")
    if not app.low_power:
        raise RuntimeError("O modo de baixo consumo não foi atualizado")

    print("Interface carregada e inicializada com sucesso!")
    print("Propriedades disponíveis:")
    print(sorted(expected_properties))

except slint.CompileError as erro:
    print("Falha ao compilar a interface:")
    for diagnostico in erro.diagnostics:
        print(diagnostico)
    raise
