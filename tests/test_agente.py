import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import agente  # noqa: E402

NOTAS = Path(__file__).resolve().parent.parent / "notas"


class PruebasBusqueda(unittest.TestCase):
    def test_encuentra_la_nota_correcta(self):
        res = agente.buscar_en_notas(NOTAS, "¿Cómo creo una rama en git?")
        self.assertEqual(res[0][0], "git-basico.md")

    def test_ignora_tildes_y_mayusculas(self):
        res = agente.buscar_en_notas(NOTAS, "TORTILLA")
        self.assertEqual(res[0][0], "receta-tortilla.md")

    def test_sin_resultados(self):
        self.assertEqual(agente.buscar_en_notas(NOTAS, "astronomía"), [])


class PruebasSeguridad(unittest.TestCase):
    def test_no_lee_fuera_de_la_carpeta(self):
        with tempfile.TemporaryDirectory() as d:
            secreto = Path(d).parent / "secreto.md"
            secreto.write_text("clave", encoding="utf-8")
            try:
                self.assertTrue(agente.leer_nota(NOTAS, "../../" + secreto.name).startswith("Error"))
                self.assertTrue(agente.leer_nota(NOTAS, "../agente.py").startswith("Error"))
            finally:
                secreto.unlink()

    def test_herramienta_desconocida(self):
        self.assertTrue(agente.ejecutar_herramienta(NOTAS, "borrar_todo", {}).startswith("Error"))


class PruebasAgente(unittest.TestCase):
    def test_responde_y_cita_la_fuente(self):
        r = agente.ejecutar_agente(agente.modelo_simulado, "¿Cómo creo una rama en git?", NOTAS)
        self.assertIn("rama", r.lower())
        self.assertIn("git-basico.md", r)

    def test_dice_que_no_lo_sabe(self):
        r = agente.ejecutar_agente(agente.modelo_simulado, "astronomía", NOTAS)
        self.assertIn("No he encontrado", r)

    def test_limite_de_pasos(self):
        def terco(mensajes, herramientas):
            return {"content": None, "tool_calls": [
                {"id": "x", "name": "buscar_en_notas", "arguments": {"consulta": "git"}}]}
        self.assertIn("máximo de pasos", agente.ejecutar_agente(terco, "git", NOTAS, pasos_max=3))


if __name__ == "__main__":
    unittest.main()
