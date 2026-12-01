// Robot periódico (servicio "worker").
//
// Cada WORKER_INTERVAL_SECONDS segundos consulta al backend las cuentas
// pendientes de aprobación (/api/internal/pendientes) y deja un registro de
// cada una. Cada grupo amplía ejecutar_ciclo() con la lógica de sus robots:
// aprobación automática, despacho de ejecuciones programadas, monitoreo de
// alertas, etc.

#include <curl/curl.h>

#include <csignal>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <sstream>
#include <string>
#include <unistd.h>

static volatile bool detener = false;

static void manejar_senal(int) { detener = true; }

static size_t acumular(char* datos, size_t tam, size_t n, void* destino) {
    static_cast<std::string*>(destino)->append(datos, tam * n);
    return tam * n;
}

static std::string get(const std::string& url, const std::string& token, long* codigo) {
    std::string cuerpo;
    CURL* curl = curl_easy_init();
    if (!curl) return cuerpo;

    std::string encabezado = "X-Internal-Token: " + token;
    curl_slist* encabezados = curl_slist_append(nullptr, encabezado.c_str());
    curl_easy_setopt(curl, CURLOPT_URL, url.c_str());
    curl_easy_setopt(curl, CURLOPT_HTTPHEADER, encabezados);
    curl_easy_setopt(curl, CURLOPT_TIMEOUT, 15L);
    curl_easy_setopt(curl, CURLOPT_WRITEFUNCTION, acumular);
    curl_easy_setopt(curl, CURLOPT_WRITEDATA, &cuerpo);

    if (curl_easy_perform(curl) == CURLE_OK) {
        curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, codigo);
    } else {
        *codigo = 0;
    }
    curl_slist_free_all(encabezados);
    curl_easy_cleanup(curl);
    return cuerpo;
}

static long post(const std::string& url, const std::string& token) {
    CURL* curl = curl_easy_init();
    if (!curl) return 0;
    std::string encabezado = "X-Internal-Token: " + token;
    curl_slist* encabezados = curl_slist_append(nullptr, encabezado.c_str());
    curl_easy_setopt(curl, CURLOPT_URL, url.c_str());
    curl_easy_setopt(curl, CURLOPT_HTTPHEADER, encabezados);
    curl_easy_setopt(curl, CURLOPT_POST, 1L);
    curl_easy_setopt(curl, CURLOPT_POSTFIELDS, "{}");
    curl_easy_setopt(curl, CURLOPT_TIMEOUT, 15L);
    long codigo = 0;
    if (curl_easy_perform(curl) == CURLE_OK) curl_easy_getinfo(curl, CURLINFO_RESPONSE_CODE, &codigo);
    curl_slist_free_all(encabezados);
    curl_easy_cleanup(curl);
    return codigo;
}

// Registra una cuenta pendiente en el log del robot.
static void registrar_pendiente(const char* id, const char* nombre_cuenta, const char* email) {
    std::cout << "[robot] Pendiente #" << id << ": " << nombre_cuenta << " <" << email << ">" << std::endl;
}

static void ejecutar_ciclo(const std::string& backend, const std::string& token) {
    long codigo = 0;
    std::string respuesta = get(backend + "/api/internal/pendientes", token, &codigo);
    if (codigo != 200) {
        std::cout << "[robot] El backend respondió " << codigo << std::endl;
        return;
    }

    std::istringstream lineas(respuesta);
    std::string linea;
    int total = 0;
    while (std::getline(lineas, linea)) {
        size_t a = linea.find('|');
        size_t b = linea.rfind('|');
        if (a == std::string::npos || a == b) continue;
        std::string id = linea.substr(0, a);
        std::string nombre = linea.substr(a + 1, b - a - 1);
        std::string email = linea.substr(b + 1);
        registrar_pendiente(id.c_str(), nombre.c_str(), email.c_str());
        long validacion = post(backend + "/api/internal/profesionales/" + id + "/validar", token);
        if (validacion == 200) std::cout << "[robot] Solicitud profesional validada: #" << id << std::endl;
        total++;
    }
    std::cout << "[robot] Ciclo terminado. Cuentas pendientes: " << total << std::endl;

}

static void ejecutar_alertas(const std::string& backend, const std::string& token) {
    long codigo_alertas = 0;
    std::string pendientes_alerta = get(backend + "/api/healthsync/internal/alertas", token, &codigo_alertas);
    if (codigo_alertas == 200) {
        std::istringstream alertas(pendientes_alerta);
        std::string id_alerta;
        int enviadas = 0;
        while (std::getline(alertas, id_alerta)) {
            if (id_alerta.empty()) continue;
            if (post(backend + "/api/healthsync/internal/alertas/" + id_alerta + "/notificar", token) == 200) enviadas++;
        }
        std::cout << "[robot] Alertas notificadas: " << enviadas << std::endl;
    }
}

int main() {
    signal(SIGTERM, manejar_senal);
    signal(SIGINT, manejar_senal);

    const char* backend = getenv("BACKEND_URL");
    const char* token = getenv("WORKER_TOKEN");
    const char* intervalo_txt = getenv("WORKER_INTERVAL_SECONDS");
    std::string url_backend = backend ? backend : "http://backend:8000";
    std::string token_worker = token ? token : "worker-token";
    int intervalo = intervalo_txt ? atoi(intervalo_txt) : 60;
    if (intervalo < 1) intervalo = 60;

    curl_global_init(CURL_GLOBAL_DEFAULT);
    std::cout << "[robot] Iniciado. Intervalo: " << intervalo << " s" << std::endl;

    int transcurrido = intervalo;
    while (!detener) {
        if (transcurrido >= intervalo) {
            ejecutar_ciclo(url_backend, token_worker);
            transcurrido = 0;
        }
        ejecutar_alertas(url_backend, token_worker);
        for (int i = 0; i < 5 && !detener; i++) usleep(200000);
        transcurrido++;
    }

    curl_global_cleanup();
    std::cout << "[robot] Detenido." << std::endl;
    return 0;
}
