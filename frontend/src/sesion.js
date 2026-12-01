// Datos no sensibles para la interfaz. La autenticación real está en la cookie HttpOnly.
import { reactive } from "vue";
import { api } from "./api";

function leerGuardado() {
  try {
    return JSON.parse(localStorage.getItem("usuario"));
  } catch {
    return null;
  }
}

export const sesion = reactive({
  usuario: leerGuardado(),

  iniciar(usuario) {
    this.usuario = usuario;
    localStorage.setItem("usuario", JSON.stringify(usuario));
  },

  async salir() {
    await api("/auth/salir", { metodo: "POST" }).catch(() => {});
    this.usuario = null;
    localStorage.removeItem("usuario");
  },

  activa() {
    return this.usuario !== null;
  },
});
