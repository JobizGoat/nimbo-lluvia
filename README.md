# Lluvia por satélite

Cada 10 minutos (aproximadamente) descarga la lluvia estimada por satélite de la NOAA
(Enterprise Rain Rate, 2 km) y publica con GitHub Pages una imagen y un resumen para
Ecuador y el mar de alrededor:

- `ahora.png`: lluvia con colores (mm/h), en proyección Mercator.
- `ahora.json`: hora de la imagen (UTC), límites, zonas de lluvia fuerte y lluvia por celdas de 0,1°.

Es una **estimación**, no lluvia medida en el suelo ni un aviso oficial.
Datos: NOAA/NESDIS, `s3://noaa-enterprise-rainrate-pds`.
