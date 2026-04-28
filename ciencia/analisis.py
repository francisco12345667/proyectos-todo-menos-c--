import numpy as np
import matplotlib.pyplot as plt

class AnalizadorCuantico:
    def __init__(self):
        # Usamos unidades atómicas simplificadas (hbar = 1, m = 1) para facilitar el cálculo
        self.hbar = 1.0
        self.m = 1.0

    def mostrar_menu(self):
        print("\n" + "="*50)
        print("🔬 ANALIZADOR DE MECÁNICA CUÁNTICA AVANZADO 🔬")
        print("="*50)
        print("1. Partícula en un Pozo de Potencial Infinito")
        print("2. Efecto Túnel (Barrera de Potencial)")
        print("3. Evolución de un Paquete de Ondas (Superposición)")
        print("4. Salir")
        print("="*50)

    def obtener_entero(self, mensaje, minimo=1):
        while True:
            try:
                valor = int(input(mensaje))
                if valor < minimo:
                    print(f"⚠️ El valor debe ser al menos {minimo}.")
                else:
                    return valor
            except ValueError:
                print("⚠️ Entrada inválida. Por favor, ingresa un número entero.")

    def obtener_flotante(self, mensaje, minimo=0.0):
        while True:
            try:
                valor = float(input(mensaje))
                if valor <= minimo:
                    print(f"⚠️ El valor debe ser mayor que {minimo}.")
                else:
                    return valor
            except ValueError:
                print("⚠️ Entrada inválida. Por favor, ingresa un número decimal.")

    def pozo_potencial(self):
        print("\n--- 1. POZO DE POTENCIAL INFINITO ---")
        n = self.obtener_entero("Ingresa el número cuántico principal (n): ", minimo=1)
        L = 1.0  # Ancho del pozo
        x = np.linspace(0, L, 1000)
        
        # Función de onda y densidad de probabilidad
        psi = np.sqrt(2/L) * np.sin(n * np.pi * x / L)
        probabilidad = np.abs(psi)**2
        energia = (n**2 * np.pi**2 * self.hbar**2) / (2 * self.m * L**2)

        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8, 8))
        fig.suptitle(f'Pozo de Potencial Infinito (Estado n={n} | Energía={energia:.2f})', fontsize=14)

        ax1.plot(x, psi, color='blue', label=r'Función de onda $\psi(x)$')
        ax1.axhline(0, color='black', linewidth=0.8, linestyle='--')
        ax1.set_ylabel(r'$\psi(x)$')
        ax1.grid(alpha=0.3)
        ax1.legend()

        ax2.plot(x, probabilidad, color='purple', label=r'Densidad de Probabilidad $|\psi(x)|^2$')
        ax2.fill_between(x, probabilidad, alpha=0.3, color='purple')
        ax2.set_xlabel('Posición (x)')
        ax2.set_ylabel(r'$|\psi(x)|^2$')
        ax2.grid(alpha=0.3)
        ax2.legend()

        plt.tight_layout()
        plt.show()

    def efecto_tunel(self):
        print("\n--- 2. EFECTO TÚNEL (BARRERA RECTANGULAR) ---")
        V0 = self.obtener_flotante("Ingresa la altura de la barrera de potencial (V0 > 0): ", minimo=0.0)
        E = self.obtener_flotante(f"Ingresa la energía de la partícula (0 < E < {V0}): ", minimo=0.0)
        
        if E >= V0:
            print("⚠️ Para el efecto túnel cuántico clásico, la energía E debe ser menor que V0.")
            return

        a = 1.0  # Ancho de la barrera
        
        # Cálculo del coeficiente de transmisión (Aproximación WKB simplificada)
        kappa = np.sqrt(2 * self.m * (V0 - E)) / self.hbar
        T = (1 + (V0**2 * np.sinh(kappa * a)**2) / (4 * E * (V0 - E)))**-1
        
        print(f"\nResultados Analíticos:")
        print(f"Coeficiente de Transmisión (Probabilidad de cruzar): {T:.6e}")
        print(f"Coeficiente de Reflexión: {1-T:.6f}")

        # Visualización de la barrera
        x = np.linspace(-2, 3, 1000)
        potencial = np.where((x >= 0) & (x <= a), V0, 0)

        plt.figure(figsize=(8, 4))
        plt.plot(x, potencial, color='red', label='Barrera de Potencial $V(x)$', linewidth=2)
        plt.axhline(E, color='green', linestyle='--', label=f'Energía de la partícula (E={E})')
        plt.fill_between(x, potencial, alpha=0.2, color='red')
        
        plt.title('Representación del Efecto Túnel Cuántico')
        plt.xlabel('Posición (x)')
        plt.ylabel('Energía')
        plt.legend()
        plt.grid(alpha=0.3)
        plt.show()

    def paquete_ondas(self):
        print("\n--- 3. PAQUETE DE ONDAS (SUPERPOSICIÓN) ---")
        k0 = self.obtener_flotante("Ingresa el momento central del paquete (k0) [Recomendado: 5 a 15]: ", minimo=0.0)
        
        x = np.linspace(-10, 10, 1000)
        sigma = 1.0  # Dispersión
        
        # Paquete de ondas gaussiano (estado coherente)
        psi = (1/(sigma * np.sqrt(np.pi)))**0.5 * np.exp(-x**2 / (2 * sigma**2)) * np.exp(1j * k0 * x)
        probabilidad = np.abs(psi)**2

        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(8, 8))
        fig.suptitle('Paquete de Ondas Gaussiano', fontsize=14)

        ax1.plot(x, np.real(psi), color='blue', label='Parte Real')
        ax1.plot(x, np.imag(psi), color='orange', alpha=0.7, label='Parte Imaginaria')
        ax1.set_ylabel(r'$\Psi(x)$')
        ax1.legend()
        ax1.grid(alpha=0.3)

        ax2.plot(x, probabilidad, color='cyan', label=r'Densidad de Probabilidad $|\Psi(x)|^2$')
        ax2.fill_between(x, probabilidad, alpha=0.3, color='cyan')
        ax2.set_xlabel('Posición (x)')
        ax2.set_ylabel(r'$|\Psi(x)|^2$')
        ax2.legend()
        ax2.grid(alpha=0.3)

        plt.tight_layout()
        plt.show()

    def ejecutar(self):
        while True:
            self.mostrar_menu()
            opcion = input("Selecciona una opción (1-4): ")
            
            if opcion == '1':
                self.pozo_potencial()
            elif opcion == '2':
                self.efecto_tunel()
            elif opcion == '3':
                self.paquete_ondas()
            elif opcion == '4':
                print("\nCerrando el entorno de análisis cuántico. ¡Hasta pronto!\n")
                break
            else:
                print("⚠️ Opción no válida. Por favor, selecciona un número del 1 al 4.")

if __name__ == "__main__":
    app = AnalizadorCuantico()
    app.ejecutar()