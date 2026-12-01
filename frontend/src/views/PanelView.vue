<script setup>
import { onMounted, ref } from "vue";
import { api } from "@/api";
import { sesion } from "@/sesion";

const cuenta = ref(null);
const nombre = ref("");
const mensaje = ref("");
const resultado = ref(null);
const error = ref("");
const creditos = ref(0);
const puntos = ref(0);
const metricas = ref([]);
const citas = ref([]);
const alertas = ref([]);
const profesionalesPendientes = ref([]);
const profesionalId = ref("");
const fechaCita = ref("");
const consentimiento = ref(false);
const alerta = ref({ metrica: "heart-rate", operador: "gt", umbral: 120 });
const transferencia = ref({ destino: "", creditos: 10 });
const notasCita = ref({});
const metricasPaciente = ref({});
let caso = "";

onMounted(async () => {
  try {
    cuenta.value = (await api(`/cuentas/${sesion.usuario.id}`)).cuenta;
    nombre.value = cuenta.value.nombre;
    const config = await api("/config");
    caso = config.caso;
    if (caso === "healthsync") await cargarHealthSync();
  } catch (e) {
    error.value = e.message;
  }
});

async function cargarHealthSync() {
  const saldo = await api("/healthsync/creditos"); creditos.value = saldo.creditos; puntos.value = saldo.puntos;
  citas.value = (await api("/healthsync/citas")).citas;
  for (const c of citas.value) if (!notasCita.value[c.id]) notasCita.value[c.id] = { diagnostico: c.diagnostico || "", notas: c.notas || "" };
  if (sesion.usuario.rol === "paciente") alertas.value = (await api("/healthsync/alertas")).alertas;
  if (sesion.usuario.rol === "admin") profesionalesPendientes.value = (await api("/healthsync/admin/profesionales")).resultados;
}

async function sincronizar() { try { const r = await api("/healthsync/wearables/sincronizar", { metodo: "POST", cuerpo: {} }); resultado.value = { importadas: r.importadas }; metricas.value = (await api("/healthsync/metricas")).metricas; } catch (e) { error.value = e.message; } }
async function verMetricas() { try { metricas.value = (await api("/healthsync/metricas")).metricas; } catch(e) { error.value=e.message; } }
async function agendar() { try { await api("/healthsync/citas", { metodo: "POST", cuerpo: { profesional_id: Number(profesionalId.value), fecha: fechaCita.value, consentimiento: consentimiento.value } }); await cargarHealthSync(); mensaje.value = "Cita confirmada. Se descontaron 10 créditos."; } catch (e) { error.value = e.message; } }
async function crearAlerta() { try { await api("/healthsync/alertas", { metodo: "POST", cuerpo: alerta.value }); alertas.value = (await api("/healthsync/alertas")).alertas; } catch(e) { error.value=e.message; } }
async function transferir() { try { await api("/healthsync/transferencias", { metodo: "POST", cuerpo: { destino: Number(transferencia.value.destino), creditos: Number(transferencia.value.creditos) } }); await cargarHealthSync(); mensaje.value="Transferencia realizada."; } catch(e) { error.value=e.message; } }
async function canjear() { try { const r=await api("/healthsync/referidos/canjear", { metodo: "POST" }); await cargarHealthSync(); mensaje.value=r.mensaje; } catch(e) { error.value=e.message; } }
async function guardarNotas(c) { try { const n=notasCita.value[c.id] || {}; await api(`/healthsync/citas/${c.id}/notas`, { metodo: "PUT", cuerpo: n }); await cargarHealthSync(); mensaje.value="Notas clínicas guardadas."; } catch(e) { error.value=e.message; } }
async function verMetricasPaciente(id) { try { metricasPaciente.value[id]=(await api(`/healthsync/metricas?paciente=${id}`)).metricas; } catch(e) { error.value=e.message; } }
async function eliminarAlerta(id) { try { await api(`/healthsync/alertas/${id}`, { metodo: "DELETE" }); alertas.value=(await api("/healthsync/alertas")).alertas; } catch(e) { error.value=e.message; } }
async function validarProfesional(id, accion) { try { await api(`/healthsync/admin/profesionales/${id}/${accion}`, { metodo: "POST" }); await cargarHealthSync(); } catch(e) { error.value=e.message; } }

async function guardarPerfil() {
  mensaje.value = "";
  error.value = "";
  try {
    cuenta.value = (await api(`/cuentas/${sesion.usuario.id}`, { metodo: "PUT", cuerpo: { nombre: nombre.value } })).cuenta;
    sesion.iniciar({ ...sesion.usuario, nombre: cuenta.value.nombre });
    mensaje.value = "Perfil actualizado.";
  } catch (e) {
    error.value = e.message;
  }
}

async function probarApiExterna() {
  error.value = "";
  resultado.value = null;
  try {
    resultado.value = await api("/ejemplo/api-externa");
  } catch (e) {
    error.value = e.message;
  }
}
</script>

<template>
  <div class="col-lg-8">
    <h1 class="h3">Panel</h1>
    <p v-if="cuenta">Bienvenido, {{ cuenta.nombre }}. Rol: <strong>{{ cuenta.rol }}</strong>.</p>

    <h2 class="h5 mt-4">Mi perfil</h2>
    <form class="d-flex gap-2 mb-3" @submit.prevent="guardarPerfil">
      <input v-model="nombre" class="form-control" />
      <button class="btn btn-dark">Guardar</button>
    </form>
    <div v-if="mensaje" class="alert alert-success py-2">{{ mensaje }}</div>

    <h2 class="h5 mt-4">API externa</h2>
    <button class="btn btn-outline-dark btn-sm" @click="probarApiExterna">Probar la API externa (simulada)</button>
    <div v-if="error" class="alert alert-danger py-2 mt-3">{{ error }}</div>
    <pre v-if="resultado" class="bg-light border rounded p-3 mt-3 small">{{ JSON.stringify(resultado, null, 2) }}</pre>

    <template v-if="caso === 'healthsync'">
      <h2 class="h5 mt-4">HealthSync</h2>
      <p>Saldo: <strong>{{ creditos }} créditos</strong> · Puntos: <strong>{{ puntos }}</strong> · Código de referido: <code>R{{ sesion.usuario.id }}</code></p>
      <button class="btn btn-sm btn-outline-success" :disabled="puntos < 100" @click="canjear">Canjear 100 puntos por un mes premium</button>
      <div v-if="sesion.usuario.rol === 'paciente'" class="d-flex flex-wrap gap-2">
        <button class="btn btn-outline-primary" @click="sincronizar">Sincronizar wearable</button>
        <button class="btn btn-outline-secondary" @click="verMetricas">Ver métricas importadas</button>
      </div>
      <ul v-if="metricas.length" class="list-group mt-2"><li v-for="m in metricas" :key="m.id" class="list-group-item">{{ m.metrica }}: {{ m.valor }} {{ m.unidad }} · {{ m.tomada_en }}</li></ul>
      <form v-if="sesion.usuario.rol === 'paciente'" class="row g-2 mt-3" @submit.prevent="agendar">
        <h3 class="h6">Agendar consulta (10 créditos)</h3>
        <div class="col-md-4"><input v-model="profesionalId" class="form-control" type="number" min="1" placeholder="ID profesional activo" required /></div>
        <div class="col-md-4"><input v-model="fechaCita" class="form-control" type="datetime-local" required /></div>
        <div class="col-md-4 form-check pt-2"><input id="consentimiento" v-model="consentimiento" class="form-check-input" type="checkbox" /><label for="consentimiento">Compartir métricas con profesional</label></div>
        <div class="col-12"><button class="btn btn-primary">Confirmar cita</button></div>
      </form>
      <form v-if="sesion.usuario.rol === 'paciente'" class="row g-2 mt-3" @submit.prevent="crearAlerta">
        <h3 class="h6">Nueva alerta de salud</h3><div class="col-md-4"><select v-model="alerta.metrica" class="form-select"><option value="heart-rate">Frecuencia cardiaca</option><option value="step-count">Pasos</option><option value="oxygen-saturation">Oxígeno</option><option value="sleep-duration">Sueño</option></select></div>
        <div class="col-md-2"><select v-model="alerta.operador" class="form-select"><option value="gt">Mayor que</option><option value="lt">Menor que</option></select></div><div class="col-md-3"><input v-model.number="alerta.umbral" type="number" class="form-control" placeholder="Umbral" /></div><div class="col-md-3"><button class="btn btn-outline-danger">Guardar alerta</button></div>
      </form>
      <form v-if="sesion.usuario.rol === 'paciente'" class="d-flex gap-2 mt-3" @submit.prevent="transferir"><input v-model="transferencia.destino" type="number" class="form-control" placeholder="ID destinatario" required /><input v-model.number="transferencia.creditos" type="number" min="1" class="form-control" /><button class="btn btn-outline-dark">Transferir créditos</button></form>
      <h3 class="h6 mt-4">Historial de consultas</h3><ul class="list-group"><li v-for="c in citas" :key="c.id" class="list-group-item">{{ c.fecha }} · {{ sesion.usuario.rol === 'paciente' ? c.profesional : c.paciente }} · {{ c.estado }} · {{ c.costo }} créditos <span v-if="c.diagnostico">— {{ c.diagnostico }}: {{ c.notas }}</span>
        <template v-if="sesion.usuario.rol === 'profesional'"><button v-if="c.consentimiento" class="btn btn-sm btn-outline-primary ms-2" @click="verMetricasPaciente(c.paciente_id)">Ver métricas con consentimiento</button><ul v-if="metricasPaciente[c.paciente_id]" class="small"><li v-for="m in metricasPaciente[c.paciente_id]" :key="m.id">{{ m.metrica }}: {{ m.valor }} {{ m.unidad }} · {{ m.tomada_en }}</li></ul><form class="row g-2 mt-2" @submit.prevent="guardarNotas(c)"><div class="col-md-4"><input v-model="notasCita[c.id].diagnostico" class="form-control" placeholder="Diagnóstico resumido" /></div><div class="col-md-6"><input v-model="notasCita[c.id].notas" class="form-control" placeholder="Notas clínicas" /></div><div class="col-md-2"><button class="btn btn-sm btn-dark">Guardar notas</button></div></form></template>
      </li></ul>
      <div v-if="sesion.usuario.rol === 'paciente' && alertas.length"><h3 class="h6 mt-4">Mis alertas</h3><ul class="list-group"><li v-for="a in alertas" :key="a.id" class="list-group-item d-flex justify-content-between">{{ a.metrica }} {{ a.operador === 'gt' ? '>' : '<' }} {{ a.umbral }} <button class="btn btn-sm btn-outline-danger" @click="eliminarAlerta(a.id)">Eliminar</button></li></ul></div>
      <div v-if="sesion.usuario.rol === 'admin'"><h3 class="h6 mt-4">Profesionales pendientes</h3><ul class="list-group"><li v-for="p in profesionalesPendientes" :key="p.id" class="list-group-item d-flex justify-content-between align-items-center"><span>{{ p.nombre }} · {{ p.email }} <img v-if="p.foto_tarjeta" :src="p.foto_tarjeta" alt="Tarjeta profesional enviada" class="d-block mt-2" style="max-width: 240px; max-height: 150px" /></span><span><button class="btn btn-sm btn-success me-2" @click="validarProfesional(p.id, 'aprobar')">Aprobar</button><button class="btn btn-sm btn-danger" @click="validarProfesional(p.id, 'rechazar')">Rechazar</button></span></li></ul></div>
    </template>
  </div>
</template>
