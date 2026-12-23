/**
 * Coloca los puntos de un grafo como si se repelieran y las líneas fueran muelles. Escribe x e y en cada punto.
 *
 * Siempre da el mismo dibujo para el mismo grafo: empieza en un círculo y no usa nada al azar.
 */
export function colocarPuntos(puntos, lineas, ancho, alto) {
  const cuantos = puntos.length,
    lado = Math.min(ancho, alto);
  enCirculo(puntos, ancho, alto, lado * 0.38);
  if (cuantos === 1) {
    puntos[0].x = ancho / 2;
    puntos[0].y = alto / 2;
    return;
  }
  const muelles = muellesDe(puntos, lineas),
    distancia = Math.sqrt((ancho * alto) / cuantos) * 0.75, // la que buscan dos puntos unidos
    vueltas = cuantos > 150 ? 220 : 320;
  let paso = lado / 6; // lo más que se mueve un punto en una vuelta; cada vez menos
  for (let vuelta = 0; vuelta < vueltas; vuelta++) {
    const empujeX = new Float64Array(cuantos),
      empujeY = new Float64Array(cuantos);
    repeler(puntos, distancia, empujeX, empujeY);
    atraer(puntos, muelles, distancia, empujeX, empujeY);
    puntos.forEach((punto, i) => {
      const x = empujeX[i] + ((ancho / 2 - punto.x) * 0.06 * distancia) / 30, // y un poco hacia el centro
        y = empujeY[i] + ((alto / 2 - punto.y) * 0.06 * distancia) / 30,
        empuje = Math.hypot(x, y) || 0.01,
        avance = Math.min(empuje, paso);
      punto.x += (x / empuje) * avance;
      punto.y += (y / empuje) * avance;
    });
    paso = Math.max(paso * 0.975, 0.5);
  }
}

function enCirculo(puntos, ancho, alto, radio) {
  puntos.forEach((punto, i) => {
    const angulo = (2 * Math.PI * i) / puntos.length + 0.3;
    punto.x = ancho / 2 + radio * Math.cos(angulo);
    punto.y = alto / 2 + radio * Math.sin(angulo);
  });
}

/** Los pares de posiciones de los puntos unidos. */
function muellesDe(puntos, lineas) {
  const posicion = new Map(puntos.map((punto, i) => [punto.id, i]));
  return lineas
    .map(({ de, a }) => [posicion.get(de), posicion.get(a)])
    .filter(([de, a]) => de !== undefined && a !== undefined && de !== a);
}

function repeler(puntos, distancia, empujeX, empujeY) {
  for (let i = 0; i < puntos.length; i++)
    for (let j = i + 1; j < puntos.length; j++) {
      let x = puntos[i].x - puntos[j].x,
        y = puntos[i].y - puntos[j].y,
        separacion = Math.hypot(x, y);
      if (separacion < 0.01) {
        // uno encima de otro: se separan hacia cualquier lado, siempre el mismo
        x = Math.cos(i + j);
        y = Math.sin(i + j);
        separacion = 0.01;
      }
      const fuerza = (distancia * distancia) / separacion;
      empujeX[i] += (x / separacion) * fuerza;
      empujeY[i] += (y / separacion) * fuerza;
      empujeX[j] -= (x / separacion) * fuerza;
      empujeY[j] -= (y / separacion) * fuerza;
    }
}

function atraer(puntos, muelles, distancia, empujeX, empujeY) {
  for (const [de, a] of muelles) {
    const x = puntos[de].x - puntos[a].x,
      y = puntos[de].y - puntos[a].y,
      separacion = Math.hypot(x, y) || 0.01,
      fuerza = (separacion * separacion) / distancia;
    empujeX[de] -= (x / separacion) * fuerza;
    empujeY[de] -= (y / separacion) * fuerza;
    empujeX[a] += (x / separacion) * fuerza;
    empujeY[a] += (y / separacion) * fuerza;
  }
}
