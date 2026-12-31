"""Etiquetas de cada noticia: sector, zona del mundo que afecta e importancia.

Son reglas escritas a mano sobre las palabras del título y del resumen (español, inglés y portugués);
no hay inteligencia artificial de por medio, así que se pueden equivocar. Los textos se comparan en
minúsculas y sin acentos. Una palabra terminada en * vale también para sus derivadas.
"""
import re
import unicodedata

SECTORES = {
    "mac": "Economía en general", "fin": "Bancos y finanzas", "tec": "Tecnología", "ene": "Energía", "ali": "Alimentos y agro",
    "sal": "Salud", "aut": "Autos y transporte", "ind": "Industria y defensa", "min": "Minería y materiales",
    "con": "Comercio y consumo", "med": "Telecomunicaciones y medios", "inm": "Construcción e inmuebles",
    "tur": "Turismo y aerolíneas", "cri": "Criptomonedas", "pol": "Política y conflictos"}

PALABRAS = {
    "mac": """inflacion, inflation, inflacao, ipc, cpi, pbi, pib, gdp, recesion, recession, recessao, desempleo, unemployment, desemprego, empleo, jobs report, payrolls, jobless,
        tasa de interes, tasas de interes, tipos de interes, interest rate*, rate cut*, rate hike*, juros, selic, banco central, central bank*, bcra, banxico, fed, reserva federal, federal reserve, bce, ecb, bank of england, boj, banco de japon, bank of japan, pboc, rbi, copom,
        deficit*, superavit, surplus, deuda publica, deuda externa, public debt, fmi, imf, banco mundial, world bank, riesgo pais, reservas, dolar, dollar, peso argentino, yen, euro, yuan, rupee, real brasileno, tipo de cambio, forex, divisas, currency,
        arancel*, tariff*, tarifas aduaneras, guerra comercial, trade war, trade deal, trade truce, acuerdo comercial, exportacion*, importacion*, exports, imports, balanza comercial, comercio exterior, trade surplus, trade deficit,
        impuesto*, retenciones, irpf, iva, taxes, tax cut*, presupuesto, budget, ajuste fiscal, salario*, wages, jubilacion*, pension*, paritaria*, poverty, pobreza, consumo privado, actividad economica, economia, economy, economic, crecimiento economico, economic growth, stagflation, estanflacion, arca, hacienda, treasury secretary, bonos del tesoro, treasury yields, bolsa familia""",
    "fin": """banco, bancos, bancari*, bank, banks, banking, banker*, credito*, credit, prestamo*, loan*, hipoteca*, mortgage*, plazo fijo, plazos fijos, tarjeta*, seguros, aseguradora*, insurer*, insurance, fintech, billetera*, mercado pago, bolsa de valores, bolsa, bolsas, ibex, merval, ibovespa, wall street, s&p 500, nasdaq, dow jones, ftse, nikkei, sensex, nifty, hang seng, kospi, stock market*, stocks, shares, acciones, equities, bonos, bonds, bond, obligaciones negociables, adr, adrs, ipo, opv, hedge fund*, private equity, fondo de inversion, fondos de inversion, fondos comunes, etf, etfs, dividend*, inversores, investors, jpmorgan, goldman sachs, morgan stanley, citi, citigroup, bank of america, wells fargo, blackrock, berkshire, mastercard, bbva, santander, caixabank, sabadell, galicia, banco macro, itau, bradesco, nubank, bancolombia, hsbc, ubs, barclays, deutsche bank, unicredit, sec charges, cnv, sebi, superfinanciera""",
    "tec": """inteligencia artificial, artificial intelligence, ia, ai, openai, chatgpt, anthropic, gemini, chip, chips, semiconductor*, microchip*, software, hardware, startup*, tech, tecnologi*, technology, big tech, ciberseguridad, cybersecurity, ciberataque*, cyberattack*, hacker*, data center*, centro de datos, centros de datos, cloud, nube, robot*, smartphone*, iphone, android, apple, google, alphabet, microsoft, nvidia, amd, intel, tsmc, broadcom, qualcomm, micron, sk hynix, samsung, asml, amazon web services, oracle, tesla optimus, palantir, ibm, sap, softbank, foxconn, huawei, tencent, alibaba, baidu, xiaomi, bytedance, globant, mercado libre, quantum, cuantic*, algoritmo*, app, apps, videojuego*, gaming, internet""",
    "ene": """petrole*, petroleo, oil, crude, crudo, brent, wti, opec*, opep*, gas natural, gas, gnl, lng, natural gas, gasolina, gasoline, nafta, naftas, diesel, gasoil, combustible*, fuel, vaca muerta, ypf, refineria*, refinery, pipeline*, gasoducto*, oleoducto*, energia, energetic*, energy, electricidad, electricity, electrica, electrico, energia eletrica, tarifa de luz, power grid, grid, renovable*, renewable*, solar, eolic*, wind farm*, nuclear, uranio, uranium, hidrogeno, hydrogen, bateria*, exxon*, chevron, shell, bp, totalenergies, repsol, petrobras, ecopetrol, pemex, aramco, equinor, pampa energia, vista energy, iberdrola, endesa, naturgy, enel, cfe, edenor, central puerto, ormuz, hormuz""",
    "ali": """alimento*, alimentari*, food, foods, comida, agro, agric*, agropecuari*, agribusiness, agronegocio*, campo argentino, cosecha*, harvest, siembra, soja, soy, soybean*, maiz, corn, trigo, wheat, girasol, arroz, rice, granos, grain*, cereal*, carne, beef, ganader*, livestock, cattle, novillo*, hacienda ganadera, frigorific*, pollo, avicola*, cerdo*, pork, leche*, lacteo*, dairy, queso, cafe, coffee, cacao, cocoa, azucar, sugar, fruta*, fruit*, hortaliza*, vino, vinos, wine, bodega*, cerveza*, beer, bebida*, beverage*, fertilizante*, fertilizer*, pesca, fishing, aceite de oliva, palm oil, aceitera*, productores, farmer*, farming, rural, sequia, nestle, danone, coca-cola, cocacola, pepsi*, unilever, mondelez, kraft heinz, mcdonald*, starbucks, ab inbev, bunge, cargill, arcor, molinos, bimbo, jbs, brf, restaurante*, restaurant*, supermercado*, tractor*, rice""",
    "sal": """salud, health, saude, farmac*, pharma*, medicamento*, drug, drugs, vacuna*, vaccine*, hospital*, clinica*, clinical trial*, ensayo clinico, biotec*, biotech, cancer, obesidad, obesity, glp-1, ozempic, wegovy, mounjaro, novo nordisk, eli lilly, pfizer, moderna, merck, novartis, roche, sanofi, astrazeneca, bayer, gsk, johnson & johnson, abbvie, unitedhealth, medicare, obra social, obras sociales, prepaga*, fda, anmat, oms, epidemi*, pandemi*, outbreak, virus, polio, dengue, sarampion, gripe aviar, bird flu, medical""",
    "aut": """auto, autos, automotri*, automovil*, automak*, automobile*, car, cars, carmaker*, coche*, vehiculo*, vehicle*, ev, evs, electric vehicle*, tesla, toyota, volkswagen, byd, stellantis, ford, general motors, honda, hyundai, kia, nissan, renault, bmw, mercedes-benz, ferrari, rivian, camion*, truck*, logistic*, transporte*, transport, ferrocarril*, tren, trenes, rail, railway*, puerto, puertos, port, ports, naviera*, shipping, maersk, buque*, tanker*, petrolero, autopista*, colectivo*, subte, uber, waymo, robotaxi*, motos, patentamiento*""",
    "ind": """industria*, industrial*, manufactur*, fabrica*, factory, factories, planta industrial, pyme*, uia, pmi, siderurg*, maquinaria, defensa, defence, defense, armament*, weapon*, arms sales, misil*, missile*, boeing, airbus, lockheed, rheinmetall, bae systems, general electric, siemens, caterpillar, embraer, textil*, quimica, chemical*, aeroespacial, aerospace, spacex, satelit*, satellite*""",
    "min": """mineria, minera*, minero*, mining, miner, miners, mina, litio, lithium, cobre, copper, oro, gold, plata y oro, silver, mineral de hierro, iron ore, hierro, acero, steel, aluminio, aluminum, aluminium, niquel, nickel, tierras raras, rare earth*, critical mineral*, minerales criticos, codelco, bhp, rio tinto, glencore, anglo american, barrick, freeport, ternium, techint, aluar, rigi, cemento, celulosa""",
    "con": """comercio*, retail*, consumo, consumer*, consumidor*, ventas minoristas, retail sales, shopping*, tienda*, store, stores, walmart, amazon, costco, carrefour, coto, inditex, zara, h&m, nike, adidas, lvmh, hermes, gucci, kering, l'oreal, lujo, luxury, moda, fashion, e-commerce, ecommerce, comercio electronico, shein, temu, mercadona, falabella, cencosud, indumentaria, ropa, tobacco, tabaco, tabacalera*, imperial brands, juguete*, toy, toys, navidad ventas, precios al consumidor, canasta, electrodomestico*""",
    "med": """telecom*, telefon*, telefonica, movistar, vodafone, at&t, verizon, t-mobile, 5g, fibra optica, starlink, streaming, netflix, disney, warner bros*, paramount, spotify, tiktok, youtube, redes sociales, social media, television, tv, broadcaster*, periodico, medios de comunicacion, hollywood, cine, publicidad, advertising, derechos de tv""",
    "inm": """inmobiliari*, inmueble*, real estate, vivienda*, housing, home sales, homebuilder*, property, alquiler*, rent, rents, rental, departamento*, construccion, construction, construtora*, obra publica, obras publicas, infraestructura, infrastructure, propiedades, expensas, evergrande, country garden, vanke, promotora*, constructora*, inquilino*, office space""",
    "tur": """turismo, turista*, tourism, tourist*, travel, viajes, viajero*, hotel*, aerolinea*, airline*, vuelo*, flight*, aeropuerto*, airport*, aviacion, aviation, avion*, latam airlines, aerolineas argentinas, iberia, iag, ryanair, lufthansa, delta air*, united airlines, air india, avianca, crucero*, cruise*, airbnb, booking, temporada de verano, temporada alta""",
    "cri": """bitcoin, btc, ethereum, ether, cripto*, crypto*, blockchain, stablecoin*, binance, coinbase, tether, usdt, solana, xrp, token*, defi, microstrategy""",
    "pol": """guerra*, war, wars, warfare, ataque, ataques, attack*, bombarde*, strike kills, airstrike*, invasion*, conflicto*, conflict, militar*, military, troops, tropas, ejercito, alto el fuego, ceasefire, tregua, truce, sancion*, sanction*, geopolit*, diplomac*, diplomat*, otan, nato, onu, elecciones, eleccion, election*, comicios, ballotage, presidente, president, prime minister, primer ministro, premier, congreso, congress, senado, senate, senador*, diputado*, parlamento, parliament, gobierno, government, governo, casa blanca, white house, trump, milei, putin, xi jinping, zelensk*, netanyahu, lula, sheinbaum, petro, golpe de estado, coup, protesta*, protest*, huelga*, corte suprema, supreme court, referendum, ministro, minister, decreto*, reforma, canciller*, migrant*, migraci*, inmigra*, hutie*, houthi*, hamas, hezbollah, drone*, dron, terroris*, narcotraf*""",
}

# país: [nombre, continente, palabras]
PAISES = {
    "ar": ["Argentina", "am", "swap con china, argentin*, buenos aires, bcra, milei, caputo, indec, vaca muerta, ypf, merval, neuquen, patagonia, santiago del estero, entre rios, chubut, arca, anses, casa rosada, bonaerense*, kicillof, rigi, pami, bopreal, cedear*, dolar blue, plazo fijo uva, uia"],
    "us": ["Estados Unidos", "am", "estados unidos, eeuu, ee.uu, ee. uu, united states, american, americans, americano*, estadounidense*, washington, wall street, trump, casa blanca, white house, fed, reserva federal, federal reserve, nueva york, new york, california, texas, florida, silicon valley, nasdaq, dow jones, s&p 500, pentagon*, estadunidense*, ftc, pce"],
    "ca": ["Canadá", "am", "canada, canadian*, canadiense*, ottawa, toronto, carney"],
    "mx": ["México", "am", "mexico, mexican*, sheinbaum, banxico, pemex, cdmx, monterrey, bmv, t-mec, usmca, infonavit, imss"],
    "br": ["Brasil", "am", "brasil, brazil, brasile*, brazilian*, lula, brasilia, sao paulo, ibovespa, petrobras, selic, copom, bovespa, bolsonaro, bolsa familia, mega-sena, haddad, itau, bradesco"],
    "cl": ["Chile", "am", "chile, chilen*, codelco, kast, boric, valparaiso, antofagasta, cochilco, ipsa, falabella"],
    "co": ["Colombia", "am", "colombia*, bogota, ecopetrol, medellin, petro, dian, bancolombia, superfinanciera, superintendencia financiera, minhacienda"],
    "pe": ["Perú", "am", "peru, peruan*, peruvian*, lima, sunat, bcrp, indecopi, essalud, petroperu"],
    "uy": ["Uruguay", "am", "uruguay*, montevideo, orsi"],
    "py": ["Paraguay", "am", "paraguay*, asuncion, itaipu"],
    "bo": ["Bolivia", "am", "bolivia*, santa cruz de la sierra, ypfb"],
    "ec": ["Ecuador", "am", "ecuador*, ecuatorian*, quito, guayaquil, noboa, sri ecuador, iess"],
    "ve": ["Venezuela", "am", "venezuela*, venezolan*, caracas, maduro, pdvsa, la guaira"],
    "cu": ["Cuba", "am", "cuba, cuban*, la habana, havana"],
    "pa": ["Panamá", "am", "panama, panamen*"],
    "cr": ["Costa Rica", "am", "costa rica, costarricense*"],
    "do": ["Rep. Dominicana", "am", "republica dominicana, dominican*"],
    "gt": ["Guatemala", "am", "guatemal*"], "sv": ["El Salvador", "am", "el salvador, salvadoren*, bukele"], "hn": ["Honduras", "am", "hondur*"], "ni": ["Nicaragua", "am", "nicarag*"], "ht": ["Haití", "am", "haiti*"],
    "es": ["España", "eu", "espana, espanol, espanola, espanoles, espanolas, spain, spanish, madrid, barcelona, malaga, sevilla, canarias, boe, psoe, cnmc, enagas, cataluna, andalucia, valencia, ibex, moncloa, cnmv, banco de espana, irpf, repsol, iberdrola, endesa, naturgy, caixabank, inditex, mercadona, bizum, telefonica, seguridad social"],
    "gb": ["Reino Unido", "eu", "reino unido, united kingdom, britain, british, britanic*, londres, london, libra esterlina, gbp/usd, england, inglaterra, scotland, escocia, bank of england, ftse, downing street, imperial brands"],
    "de": ["Alemania", "eu", "alemania, germany, germans, aleman*, berlin, bundesbank, merz, dax, volkswagen, rheinmetall, frankfurt"],
    "fr": ["Francia", "eu", "francia, france, french, frances, francesa, franceses, paris, macron, cac 40, airbus"],
    "it": ["Italia", "eu", "italia, italy, italian*, roma, rome, milan, meloni, unicredit"],
    "nl": ["Países Bajos", "eu", "paises bajos, netherlands, dutch, holand*, neerland*, amsterdam, asml"],
    "be": ["Bélgica", "eu", "belgica, belgium, belga*, belgian*"], "ch": ["Suiza", "eu", "suiza, suizo, suizos, suizas, switzerland, swiss, zurich, ginebra, geneva, ubs, nestle"],
    "at": ["Austria", "eu", "austria*, viena, vienna"], "pt": ["Portugal", "eu", "portugal, portugues*, lisboa, lisbon"], "ie": ["Irlanda", "eu", "irlanda, ireland, irish, irlandes*, dublin"],
    "se": ["Suecia", "eu", "suecia, sweden, swedish, suec*, stockholm, estocolmo"], "no": ["Noruega", "eu", "noruega, norway, norwegian*, norueg*, oslo"], "dk": ["Dinamarca", "eu", "dinamarca, denmark, danish, danes*, groenlandia, greenland, novo nordisk, maersk"], "fi": ["Finlandia", "eu", "finlandia, finland, finnish, finland*"],
    "pl": ["Polonia", "eu", "polonia, poland, polish, polac*, varsovia, warsaw"], "ua": ["Ucrania", "eu", "ucrania, ukraine, ukrainian*, ucranian*, kiev, kyiv, zelensk*"], "ru": ["Rusia", "eu", "rusia, russia*, ruso, rusos, rusa, rusas, moscu, moscow, putin, kremlin"],
    "gr": ["Grecia", "eu", "grecia, greece, greek, grieg*"], "hu": ["Hungría", "eu", "hungria, hungary, hungarian*, hungar*, orban"], "cz": ["Chequia", "eu", "chequia, republica checa, czech"], "ro": ["Rumania", "eu", "rumania, romania*"],
    "cn": ["China", "as", "china, chinese, chino, chinos, chinas, beijing, pekin, shanghai, shenzhen, xi jinping, pboc, huawei, byd, alibaba, tencent, yuan"],
    "hk": ["Hong Kong", "as", "hong kong, hang seng, hkex"], "tw": ["Taiwán", "as", "taiwan*, taipei, tsmc, taiwanes*"],
    "jp": ["Japón", "as", "japon, japan*, japones*, tokio, tokyo, nikkei, boj, yen, toyota, takaichi"], "kr": ["Corea del Sur", "as", "corea del sur, coreia do sul, south korea*, s. korea*, korean, surcorean*, seul, seoul, kospi, samsung, sk hynix, hyundai"], "kp": ["Corea del Norte", "as", "corea del norte, north korea*, n. korea*, norcorean*, pyongyang, kim jong"],
    "in": ["India", "as", "india, indian, indians, indio, india's, mumbai, delhi, modi, rbi, sebi, rupee, sensex, nifty, adani, reliance industries, tata, infosys"],
    "id": ["Indonesia", "as", "indonesia*, jakarta"], "sg": ["Singapur", "as", "singapur, singapore*, sgx"], "my": ["Malasia", "as", "malasia, malaysia*"], "th": ["Tailandia", "as", "tailandia, thailand, thai, bangkok"], "vn": ["Vietnam", "as", "vietnam*, hanoi"], "ph": ["Filipinas", "as", "filipinas, philippine*, manila"], "pk": ["Pakistán", "as", "pakistan*"], "bd": ["Bangladés", "as", "bangladesh*, banglades"], "lk": ["Sri Lanka", "as", "sri lanka*"],
    "il": ["Israel", "as", "israel*, netanyahu, tel aviv, jerusalem, jerusalen, idf"], "ps": ["Palestina", "as", "palestin*, gaza, hamas, cisjordania, west bank"], "ir": ["Irán", "as", "iran, irani*, iranian*, teheran, tehran"], "iq": ["Irak", "as", "irak, iraq*, bagdad, baghdad"], "sa": ["Arabia Saudita", "as", "arabia saudi*, saudi*, riad, riyadh, aramco"], "ae": ["Emiratos Árabes", "as", "emiratos*, uae, emirati*, dubai, abu dhabi, adnoc"], "qa": ["Catar", "as", "catar, qatar*"], "ye": ["Yemen", "as", "yemen*, hutie*, houthi*"], "sy": ["Siria", "as", "siria, syria*, damasco"], "lb": ["Líbano", "as", "libano, lebanon, lebanese, hezbollah"], "om": ["Omán", "as", "oman, omani"], "tr": ["Turquía", "as", "turquia, turkiye, turkish, turco, turca, erdogan, ankara, estambul, istanbul"], "af": ["Afganistán", "as", "afgan*, afghan*, taliban*"], "kz": ["Kazajistán", "as", "kazaj*, kazakh*"],
    "za": ["Sudáfrica", "af", "sudafrica*, south africa*, johannesburg, eskom, rand"], "ng": ["Nigeria", "af", "nigeria*, abuja, dangote, naira, cbn, fccpc, ngx"], "eg": ["Egipto", "af", "egipto, egypt*, egipci*, el cairo, cairo, suez"], "ma": ["Marruecos", "af", "marruecos, morocco, moroccan*, marroqui*"], "ke": ["Kenia", "af", "kenia, kenya*, nairobi"], "et": ["Etiopía", "af", "etiopia, ethiopia*"], "gh": ["Ghana", "af", "ghana*"], "sd": ["Sudán", "af", "sudan, sudanes*"], "cd": ["R. D. del Congo", "af", "congo, congo*"], "dz": ["Argelia", "af", "argelia, algeria*"], "ao": ["Angola", "af", "angola*"], "ly": ["Libia", "af", "libia, libya*"], "sn": ["Senegal", "af", "senegal*"], "tz": ["Tanzania", "af", "tanzania*"], "ug": ["Uganda", "af", "uganda*"], "zm": ["Zambia", "af", "zambia*"], "zw": ["Zimbabue", "af", "zimbabw*, zimbabue"], "tn": ["Túnez", "af", "tunez, tunisia*"], "mz": ["Mozambique", "af", "mozambi*"], "rw": ["Ruanda", "af", "ruanda, rwanda*"], "ml": ["Malí", "af", "mali, malian*"], "ci": ["Costa de Marfil", "af", "costa de marfil, ivory coast"],
    "cm": ["Camerún", "af", "camerun, cameroon*"], "gn": ["Guinea", "af", "guinea, guinean*"], "so": ["Somalia", "af", "somalia, somali, somalis"], "na": ["Namibia", "af", "namibia*"], "bw": ["Botsuana", "af", "botswana*, botsuana"], "mw": ["Malaui", "af", "malawi*, malaui"], "mg": ["Madagascar", "af", "madagascar"], "ne": ["Níger", "af", "niger"], "bf": ["Burkina Faso", "af", "burkina*"], "sl": ["Sierra Leona", "af", "sierra leone*, sierra leona"], "lr": ["Liberia", "af", "liberia*"], "mu": ["Mauricio", "af", "mauritius"], "ss": ["Sudán del Sur", "af", "south sudan*, sudan del sur"],
    "pr": ["Puerto Rico", "am", "puerto rico, puertorriquen*"], "jm": ["Jamaica", "am", "jamaica*"], "gy": ["Guyana", "am", "guyana*"], "tt": ["Trinidad y Tobago", "am", "trinidad y tobago, trinidad and tobago"],
    "bg": ["Bulgaria", "eu", "bulgaria*, bulgaro*"], "hr": ["Croacia", "eu", "croacia, croatia*"], "rs": ["Serbia", "eu", "serbia*, serbio*"], "by": ["Bielorrusia", "eu", "bielorrus*, belarus*"], "lt": ["Lituania", "eu", "lituan*, lithuania*"], "lv": ["Letonia", "eu", "letonia, latvia*"], "ee": ["Estonia", "eu", "estonia*"], "sk": ["Eslovaquia", "eu", "eslovaquia, slovakia*"], "si": ["Eslovenia", "eu", "eslovenia, slovenia*"], "md": ["Moldavia", "eu", "moldavia, moldova*"], "is": ["Islandia", "eu", "islandia, iceland*"], "lu": ["Luxemburgo", "eu", "luxemburgo, luxembourg"],
    "kw": ["Kuwait", "as", "kuwait*"], "jo": ["Jordania", "as", "jordania, jordanian*"], "bh": ["Baréin", "as", "bahrain*, barein"], "mm": ["Birmania", "as", "myanmar, birmania"], "np": ["Nepal", "as", "nepal*"], "kh": ["Camboya", "as", "camboya, cambodia*"], "mn": ["Mongolia", "as", "mongolia*"], "uz": ["Uzbekistán", "as", "uzbek*"], "az": ["Azerbaiyán", "as", "azerbai*"], "am": ["Armenia", "as", "armenia*"],
    "fj": ["Fiyi", "oc", "fiji*, fiyi"], "pg": ["Papúa N. Guinea", "oc", "papua*"],
    "au": ["Australia", "oc", "australia*, sydney, sidney, melbourne, asx, rba, canberra, queensland"], "nz": ["Nueva Zelanda", "oc", "nueva zelanda, new zealand*, nz, auckland, wellington, fonterra"],
}
CONTINENTES = {"am": "América", "eu": "Europa", "as": "Asia", "af": "África", "oc": "Oceanía"}
REGIONES = {
    "am": "latin ncap, america latina, latinoamerica*, latin america*, latam, mercosur, sudamerica*, south america*, centroamerica*, caribe, caribbean",
    "eu": "europa, europe, europeo, europea, europeos, europeas, european, europeans, union europea, european union, eurozone, eurozona, zona euro, bce, ecb, bruselas, brussels, comision europea, european commission, lagarde, stoxx, el euro, eur/usd",
    "as": "asia, asian, asiatic*, sudeste asiatico, southeast asia*, asean, medio oriente, oriente medio, oriente proximo, middle east*, golfo persico, gulf states, gcc",
    "af": "africa, african, africans, africano*, subsaharian*, sub-saharan",
    "oc": "oceania, pacific islands"}
# lo que mueve a todo el mundo, ocurra donde ocurra
GLOBAL = """economia mundial, economia global, global economy, world economy, mercados globales, mercados mundiales, global markets, global market, global trade, global stocks, global demand, global supply, acciones mundiales, bolsas mundiales, comercio mundial, comercio global, world trade, guerra comercial, trade war,
    g20, g7, brics, cop31, opep*, opec*, brent, wti, precio del petroleo, precios del petroleo, precio internacional, oil price*, petroleo sube, petroleo baja, el petroleo, crude oil, crude prices,
    reserva federal, federal reserve, la fed, the fed, fed's, precio del oro, gold price*, el oro, bitcoin, ethereum, criptomercado, crypto market*, crisis financiera global, ormuz, hormuz, mar rojo, red sea, aranceles globales, a nivel mundial, a nivel global, en todo el mundo, worldwide, tregua comercial, trade truce, dollar index, dxy"""
GLOBAL_SOLO = """fmi, imf, banco mundial, world bank, omc, wto, onu, cambio climatico, climate change, cadena de suministro, supply chains, global, globales, mundial, world's, mundo, oro, gold, plata, silver, cobre, copper, petroleo, oil, crudo, dolar, cripto*, crypto*, stablecoin*, blockchain, ethereum, forex"""
# si no nombra un lugar, vale el país de la empresa
SEDES = {
    "us": "nvidia, apple, microsoft, amazon, google, alphabet, openai, anthropic, tesla, spacex, boeing, jpmorgan, goldman sachs, morgan stanley, walmart, palantir, intel, amd, micron, broadcom, qualcomm, exxon*, chevron, netflix, disney, warner bros*, paramount, citigroup, bank of america, blackrock, berkshire, pfizer, moderna, eli lilly, nike, starbucks, mcdonald*, coca-cola, pepsi*, uber, waymo, coinbase, general motors, ford, oracle, ibm, hollywood, motorola, cloudflare, elon musk, altman, roblox, palo alto networks, rivian, t-mobile, verizon",
    "gb": "shell, barclays, hsbc, unilever, astrazeneca, gsk, rolls-royce, vodafone, tesco", "jp": "nissan, honda, renesas, sony, softbank, nintendo, mitsubishi, nippon*, kobe steel, hitachi, panasonic", "kr": "kia, lg electronics, posco",
    "cn": "xiaomi, baidu, bytedance, tiktok, shein, temu, evergrande, vanke, catl, nio, xpeng", "de": "siemens, bmw, mercedes-benz, sap, bayer, commerzbank, deutsche bank, allianz, adidas, basf", "fr": "lvmh, totalenergies, sanofi, renault, hermes, carrefour, kering, danone, l'oreal",
    "ch": "novartis, roche, glencore, credit suisse", "it": "eni, ferrari, enel, intesa sanpaolo", "se": "spotify, ericsson, volvo, h&m", "es": "bbva, sabadell, grifols, acciona, solaria, cellnex", "sa": "sabic", "in": "wipro, flipkart, hdfc, zomato",
    "ar": "mercado libre, globant, pampa energia, vista energy, techint, arcor, galicia, aluar, mercado pago", "br": "jbs, embraer, nubank, brf", "mx": "bimbo, cemex, femsa, america movil", "cl": "cencosud, latam airlines, sqm"}

# importancia: [puntos, motivo, palabras]. Se suma lo que aparece; ver `importancia`
PESOS = [
    (5, "ataque o tregua", "bombarde*, airstrike*, ataque aereo, ataques aereos, misil*, missile*, golpe de estado, coup, ataques contra petroleros, tanker attack*, declara la guerra, alto el fuego, ceasefire, tregua, truce, ataca, atacan, atacar, atacaron, invade"),
    (3, "guerra o conflicto", "guerra, war, wars, invasion, ataque, ataques, attack, attacks, conflicto armado, tropas, troops, escalada militar, hutie*, houthi*, amenaza militar, dron, drones, explosion, explosions, shelling, hostages, rehenes, enfrentamientos"),
    (5, "decisión de tasas", "recorta la tasa, recorta tasas, baja la tasa, baja las tasas, sube la tasa, sube las tasas, sube los tipos, baja los tipos, mantiene la tasa, mantiene los tipos, cuts rates, cut rates, raises rates, hikes rates, holds rates, rate cut, rate hike, rate decision, decision de tasas, corta juros, mantem selic, corta a selic"),
    (2, "banco central", "banco central, central bank*, reserva federal, federal reserve, fed, bce, ecb, bcra, banxico, bank of england, bank of japan, boj, banco de japon, copom, selic, pboc, rbi"),
    (3, "ciberataque", "ciberataque*, cyberattack*, cyber attack*, hackeo*"),
    (3, "quiebra", "quiebra, quiebras, bankrupt*, insolven*, concurso de acreedores, chapter 11"),
    (4, "crisis", "default, cesacion de pagos, bailout, rescate financiero, corrida, bank run, crisis financiera, financial crisis, colapso, colapsa, collapse*, crash, panic, panico, estado de emergencia, state of emergency"),
    (3, "aranceles o sanciones", "arancel*, tariff*, sancion*, sanction*, embargo, guerra comercial, trade war, export control*, restricciones, restrictions, curbs, control de exportaciones, controles de exportacion, export curbs, tregua comercial, trade truce, trade deal, acuerdo comercial, restricciones a la exportacion, chip export*, ley de chips, leyes de chips, chip bill*, controles a los envios, exportacion de chips, exportacion de semiconductores"),
    (3, "dato económico clave", "inflacion de, inflacion fue, inflacion sube, inflacion baja, inflacion subio, inflacion bajo, inflation rises, inflation falls, inflation slows, inflation eases, inflation stays, core inflation, services inflation, inflacion industrial, ipc de, cpi, pib crece, pib cae, pbi crecio, pbi cayo, gdp grew, gdp growth, gdp shrank, recesion, recession, jobs report, payrolls, tasa de desempleo, unemployment rate, la pobreza, consumo cayo, consumo crecio, el consumo cae, consumer sentiment, consumer confidence, confianza del consumidor, ventas minoristas, retail sales, actividad economica, produccion industrial, industrial production, pib crecio, pib avanza, economia crece, economia crecio, economia cayo, economy grew, desemprego"),
    (2, "economía", "inflacion, inflation, pbi, pib, gdp, deficit, superavit, riesgo pais, reservas del bcra, reservas brutas, deuda, devaluacion, devalua*, desempleo, tasas de interes, tipos de interes, interest rates, fmi, imf, presupuesto, budget, reforma*, crecimiento economico, retenciones"),
    (3, "compra o fusión de empresas", "opa, takeover, acquisition, acquire*, to buy, merger*, fusion, fusiona*, adquiere, adquisicion, compra de, buyout, adquirir, privatizacion, privatiza*, nacionaliza*, expropia*, take control, merge, toma de control, takes over, tie-up"),
    (2, "movimiento fuerte", "se desploma*, desplome, se dispara*, plunge*, plummet*, soar*, surges, surged, shares surge, stocks surge, prices surge, tumble*, slump*, record, maximo historico, minimo historico, all-time high, rally, se hunde, derrumbe, cae mas de, minimo de, maximo desde, nivel mas alto, nivel mas bajo"),
    (3, "suministro de energía", "oil pipeline, oleoducto*, gasoducto*, refiner*, corte de gas, emergencia energetica, power outage*, blackout*, apagon*"),
    (2, "petróleo", "opep*, opec*, brent, petrole*, oil price*, crude, ormuz, hormuz"),
    (3, "elecciones o cambio de gobierno", "elecciones presidenciales, adelanta sus elecciones, presidential election*, caida del gobierno, disuelve el, elecciones, election*, ballotage, renuncia, resigns, dimite, destitu*, impeach*, corte suprema, supreme court"),
    (2, "regulación o justicia", "antimonopolio, antitrust, multa*, fine, fined, fines, demanda, lawsuit*, sues, investiga*, probe, prohibe, ban, bans, banned, suspender, suspende, regulador*, regulator*, decreto, decretos, proyecto de ley, impuesto a, signs bill, firma la ley, aprueba, aprobo"),
    (1, "empresa o mercado", "wall street, merval, ibex, stocks, acciones, bonos, bonds, ipo, opv, despidos, layoffs, paro, paro general, huelga, strike, wall street, sensex, nifty, s&p 500, el dolar, el euro, emergencia agropecuaria, central nuclear, aumentos impositivos, rebaja crediticia, downgrade*, moody's, fitch, inversion, inversiones, investment, invertira, millones, million, ganancias, earnings, profit*, beneficio*, exportacion*, exports, tarifas, combustible*"),
]
GRANDES = {"us", "cn"}
# notas de servicio, opinión y curiosidades: siempre bajas
MENORES = """las claves de, lo exige, por disposicion de, asi es, asi funciona, esta es, estos son, cuales son, quienes cobran, por que, consejo, stocks to watch, chart of the day, playbook, market highlights, price today, precio de la plata hoy, precio del, cuando pagan, fechas de, como hacer, como sacar, como calcular, como saber, cuanto cobr*, cuanto gana*, cuanto rinde, cuando cobr*, cuando se cobra, calendario de pago*, paso a paso, consejos, tips, trucos, guia para, todo lo que, que es, que significa, quien es, quienes son, opinion, columna, editorial, entrevista, interview, podcast, review, resena, best, how to, what to know, here's how, here's why, why i, i put, my wife, my husband, a cuanto, minuto a minuto, cotizacion hoy, hoy jueves, hoy viernes, hoy lunes, hoy martes, hoy miercoles, hoy sabado, hoy domingo, en que horario, horario*, abren, feriado*, dias no laborables, holiday hours, gift*, regalo*, descuento*, promocion*, deals, ofertas, black friday, cyber monday, cartelera, estreno*, serie de, pelicula*, trailer, episode, viral, curios*, tecnica de, en fotos, in pictures, photos, quiz, analysis, analisis, predictions, predicciones, 2027:, ranking, las mejores, los mejores, mejores"""
# lo que no es del tema: se descarta salvo que sea de un medio especializado y trate de otra cosa
AJENO = """diluvio, alertan por, alerta meteorologica, alerta amarilla, box office, videojuegos gratis, horoscopo, receta*, quiniela, loteria, sorteo, sorteado, mega-sena, dia de sorte, lotofacil, lotomania, quina, timemania, baloto, resultado do concurso, futbol, football, soccer, liga mx, champions league, partido de, gol de, tenis, tennis, nba, nfl, cricket, rugby, basquet, formula 1, f1, frases, felicitaciones, villancico*, santa claus llega, papa noel, celebrity, famoso*, farandula, novela, telenovela, pelicula*, films, perro, actriz, actor, cantante, singer, concierto, concert, movie, album, reality, gran hermano, boda, wedding, divorc*, mascota*, dog, cat, signo del zodiaco, efemerides, clima hoy, pronostico del tiempo, weather forecast, temblor hoy, sismo hoy, crucigrama, santoral, accidente de transito, homicidio, asesin*, murder*, femicidio, robo a, stabbing, shooting, copa libertadores, boca juniors, river plate, seleccion argentina, mundial de, olimpi*, olympic*, harry potter, star wars, maquillaje, dieta, ejercicios, relajacion, jugador*, entrenador, torneo, amistoso, golf, boxeo, lego, videoclip, frasi, lidl, aldi, wordle, cocina, plantas en casa, limpiar, ascensor"""


def plano(t):
    return unicodedata.normalize("NFD", t.replace("’", "'").replace("‘", "'")).encode("ascii", "ignore").decode().lower()


def patron(palabras):
    """Una sola expresión con todas las palabras de una lista."""
    partes = []
    for p in palabras.replace("\n", " ").split(","):
        p = " ".join(p.split())
        if p:
            partes.append(re.escape(p).replace(r"\*", r"\w*").replace(r"\ ", r"\s+"))
    partes.sort(key=len, reverse=True)
    return re.compile(r"(?<![\w&])(?:" + "|".join(partes) + r")(?!\w)")


P_SECTOR = {k: patron(v) for k, v in PALABRAS.items()}
P_PAIS = {k: patron(v[2]) for k, v in PAISES.items()}
P_REGION = {k: patron(v) for k, v in REGIONES.items()}
P_SEDE = {k: patron(v) for k, v in SEDES.items()}
P_GLOBAL, P_GLOBAL_SOLO, P_MENOR, P_AJENO = patron(GLOBAL), patron(GLOBAL_SOLO), patron(MENORES), patron(AJENO)
# expresiones que contienen otra palabra de las listas y quieren decir otra cosa
NO_GUERRA = re.compile(r"(?:guerra|tregua) (?:comercial|arancelaria|de precios|de chips|tecnologica)|(?:trade|price|chip|tariff|bidding|talent) (?:war|truce)s?|war (?:premium|chest)|heart attack|tregua navidena en los mercados")
NO_PAIS = re.compile(r"\b(?:latin|south|north|central|anglo|pan) american?s?\b|new mexico|america movil|british columbia|west bank")
MUERTES = patron("muertos, muertes, mata a, matan a, killed, kills, dead, casualties, victimas, deaths")
P_PESOS = [(n, m, patron(p)) for n, m, p in PESOS]
# siglas que en minúsculas serían otra palabra ("us", "ue"): se buscan en el texto original
SIGLAS = [("us", re.compile(r"(?<![\w.$])(?:U\.S\.|US|USA|EE\.? ?UU\.?|EUA)(?![\w$])(?! ?\$)")), ("gb", re.compile(r"\b(?:UK|U\.K\.)(?!\w)")),
          ("de", re.compile(r"\bGerman\b")), ("tr", re.compile(r"\bTurkey\b(?! prices| dinner)")), ("ng", re.compile(r"(?<!Los )\bLagos\b"))]
# marcas que en minúsculas son palabras comunes: solo con mayúscula
MARCAS = {"tec": re.compile(r"\bMeta\b(?! de| del| fiscal)"), "min": re.compile(r"\bVale\b(?! la| de)"), "fin": re.compile(r"\bVisa\b(?! de| para)"),
          "med": re.compile(r"\b(?:Claro|Orange)\b(?!,| que)"), "con": re.compile(r"\bTarget\b(?! price)"), "ene": re.compile(r"\bBP\b")}
MONTO = re.compile(r"(\d[\d.,]*)\s*(billones|trillion|trilhao|trilhoes|mil millones|billion|bilhao|bilhoes|bi\b|bn\b|b\b|millones|million|milhoes|m\b)")


OTRA_MONEDA = re.compile(r"\b(?:yenes|yen|won|rupees|rupias|crore|naira|pesos|guaranies)\b|\bn\d")
DURA = re.compile(r"us\$|u\$s|usd|dolares|dollars|eur\b|euros|libras|r\$|[£€]")


def millones(texto, crudo, idioma):
    """El monto más grande que nombra el texto, en millones de dólares a grandes rasgos."""
    mayor = 0
    for m in MONTO.finditer(texto):
        n, u = m[1].rstrip(".,"), m[2]
        if u in ("b", "m") and not re.search(r"[$]\s*$", texto[:m.start()]) and not re.search(r"[£€]", crudo):
            continue
        if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", n):
            n = n.replace(",", "")
        elif re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", n):
            n = n.replace(".", "").replace(",", ".")
        else:
            n = n.replace(",", ".")
        try:
            v = float(n)
        except ValueError:
            continue
        # en español, un billón es un millón de millones
        v *= 1e6 if u in ("billones", "trillion", "trilhao", "trilhoes") else 1000 if u in ("mil millones", "billion", "bn", "b", "bi", "bilhao", "bilhoes") else 1
        cerca = texto[max(0, m.start() - 6):m.end() + 14]
        if OTRA_MONEDA.search(cerca) or re.search("[₦₹¥₩₱]", crudo) or idioma == "es" and "$" in cerca and not DURA.search(cerca):
            v /= 1000  # pesos y otras monedas de muchos ceros
        mayor = max(mayor, v)
    return mayor


def sectores(titulo, resumen, propio, crudo=""):
    puntos = {}
    sin_t, sin_r = NO_GUERRA.sub(" ", titulo), NO_GUERRA.sub(" ", resumen)
    for k, p in P_SECTOR.items():
        t, r = (sin_t, sin_r) if k == "pol" else (titulo, resumen)
        n = 3 * len(set(p.findall(t))) + min(2, len(set(p.findall(r))))
        if k in MARCAS and MARCAS[k].search(crudo):
            n += 3
        if k == propio:
            n += 2
        if n >= 2:
            puntos[k] = n
    if not puntos:
        return []
    # "economía" y "política" son lo más amplio: ceden si hay un rubro concreto igual de claro
    orden = sorted(puntos, key=lambda k: (-(puntos[k] - (.5 if k in ("mac", "pol") else 0)), k))
    mejor = puntos[orden[0]]
    return [k for k in orden if puntos[k] >= max(2, mejor * .5)][:3]


GOBIERNO = patron("el gobierno, gobierno nacional, la provincia, el pais, el banco central, governo")


# «EU» es la Unión Europea en inglés y Estados Unidos en castellano
SIGLA_UE = {"en": [("+eu", re.compile(r"\bEU\b"))], "es": [("+eu", re.compile(r"\bUE\b")), ("us", re.compile(r"\bEU\b"))], "pt": [("+eu", re.compile(r"\bUE\b"))]}


def zonas(crudo_t, crudo_r, titulo, resumen, idioma, local, casa=None):
    """Países y continentes que nombra, y si alcanza a todo el mundo.
    `local`: país del medio, si solo cubre el suyo. `casa`: país probable cuando no se nombra ninguno."""
    def hallar(t, crudo):
        sin = NO_PAIS.sub(" ", t)
        ps = {k: m.start() for k, p in P_PAIS.items() if (m := p.search(sin if k != "ps" else t))}
        cs = {k: m.start() for k, p in P_REGION.items() if (m := p.search(t))}
        for k, p in SIGLAS + SIGLA_UE[idioma]:
            if m := p.search(crudo):
                (cs if k[0] == "+" else ps).setdefault(k.lstrip("+"), m.start())
        return sorted(ps, key=ps.get), sorted(cs, key=cs.get)
    ps, cs = hallar(titulo, crudo_t)
    mundo = bool(P_GLOBAL.search(titulo))
    if local and local not in ps and ps and GOBIERNO.search(titulo):
        ps.insert(0, local)  # «El Gobierno…» en un medio argentino es el argentino
    if not ps and not cs and not mundo:
        sedes = [k for k, p in P_SEDE.items() if p.search(titulo)]
        if local:
            ps = sedes if sedes and not GOBIERNO.search(titulo) else [local]
        else:
            mundo = not sedes and bool(P_GLOBAL_SOLO.search(titulo))
            if not mundo:
                ps, cs = (sedes, []) if sedes else hallar(resumen, crudo_r)
                ps = ps[:2]
                if not ps and not cs:
                    ps = [casa] if casa else []
                    mundo = not casa and bool(P_GLOBAL.search(resumen) or P_GLOBAL_SOLO.search(resumen))
    cs = [c for c in cs if not any(PAISES[p][1] == c for p in ps[:3])] if len(ps) > 1 else cs
    return ps[:3], cs[:2], mundo


def importancia(titulo, resumen, crudo, idioma, paises, mundo, medios):
    """De los puntos a baja, media o alta, con los motivos. `medios`: cuántos la publicaron."""
    puntos, motivos, belico = 0, [], 0
    sin_t, sin_r = NO_GUERRA.sub(" ", titulo), NO_GUERRA.sub(" ", resumen)
    for n, motivo, p in P_PESOS:
        guerra = motivo in ("ataque o tregua", "guerra o conflicto")
        if p.search(sin_t if guerra else titulo):
            if guerra:
                n = min(n, 7 - belico) if belico else n
                belico += n
            puntos += n
            motivos.append((n, motivo))
        elif n >= 3 and p.search(sin_r if guerra else resumen):
            puntos += 1
    if belico >= 5 and MUERTES.search(titulo):
        puntos += 2
        motivos.append((4, "hay víctimas"))
    m = millones(titulo, crudo, idioma) or millones(resumen, "", idioma) * .4
    if m >= 10000:
        puntos += 3
        motivos.append((3, "monto muy grande"))
    elif m >= 1000:
        puntos += 1.5
        motivos.append((1.5, "monto grande"))
    if puntos:
        if mundo and puntos >= 2:
            puntos += 2
            motivos.append((2, "alcance global"))
        elif GRANDES & set(paises):
            puntos += 1
    if medios > 1:
        puntos += min(4, 1.5 * (medios - 1))
        motivos.append((2.5, f"la publicaron {medios} medios"))
    if P_MENOR.search(titulo) or titulo.rstrip().endswith("?") or "¿" in crudo:
        puntos = min(puntos * .4, 5)
        motivos = [(9, "nota de servicio, análisis u opinión")]
    nivel = "alta" if puntos >= 7 else "media" if puntos >= 3 else "baja"
    return nivel, [t for _, t in sorted(motivos, key=lambda x: -x[0])][:3]


def ajena(titulo, sect, crudo, general):
    """Si no es del tema. En los canales que cubren de todo, el título tiene que nombrar algún sector."""
    if not sect or P_AJENO.search(titulo) or "★" in crudo:
        return True
    return general and not any(p.search(titulo) for p in P_SECTOR.values()) and not any(p.search(crudo) for p in MARCAS.values())
