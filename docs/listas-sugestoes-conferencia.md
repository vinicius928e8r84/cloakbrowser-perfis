# Conferência dos sites das listas sugeridas (ticket 70)

Cada um dos 600 sites (10 listas de 60) foi aberto numa janela nova, sem perfil, sem cookies e sem nunca digitar nada, num Chrome comum (Playwright, sem o motor do CloakBrowser), com o idioma do país da lista. Entrou na lista só o site que:

- respondeu com sucesso (código abaixo de 400) na página inicial;
- terminou numa página com conteúdo (a conferência lê o texto da página, 5 segundos depois de abrir);
- terminou no mesmo site ou, quando o site mudou de endereço dentro da mesma organização (por exemplo órgãos do governo que passaram para `gov.br` ou `gob.mx`), no endereço novo, marcado abaixo;
- não terminou numa página de login, de bloqueio contra robô, de domínio à venda nem de erro de certificado;
- não mostrava campo de senha como porta de entrada. Alguns sites têm um botão opcional de entrar no topo (por exemplo o YouTube), mas a página aparece inteira sem ele.

Sites que bloqueavam o navegador de teste (403, 401, pedido de verificação) foram trocados por outros que abrem. Isso diz que o site abre para um navegador comum numa rede comum; não prova que abre na rede de saída de cada proxy. Os sites de "conteúdo adulto" (portão de idade, sem login) abrem do mesmo jeito; a conferência só abriu a página inicial e não clicou em nada.

Na coluna "Abriu em": `=` quer dizer o mesmo site; outro endereço quer dizer que ele redirecionou para lá.

Páginas de abertura com pouco texto, mas sem login: `canada.ca`, `pc.gc.ca`, `ontario.ca`, `statcan.gc.ca` e `elections.ca` mostram a tela de escolha de idioma do governo do Canadá.

## Geral (inglês)

| Site | Tipo | Abriu em | Título da página |
|---|---|---|---|
| bbc.com | notícias | = | BBC Home / Breaking News, World News, US News, Sports, Business, Innovation, Cli |
| cbsnews.com | notícias | = | CBS News / Breaking News, Top Stories & Exclusive Coverage |
| apnews.com | notícias | = | Associated Press News: Breaking News, Latest Headlines and Videos / AP News |
| theguardian.com | notícias | = | Latest news, sport and opinion from the Guardian |
| npr.org | notícias | = | NPR - Breaking News, Analysis, Music, Arts & Podcasts : NPR |
| aljazeera.com | notícias | = | Breaking News, World News and Video from Al Jazeera |
| cnn.com | notícias | = | Breaking News, Latest News and Videos / CNN |
| nbcnews.com | notícias | = | NBC News - Breaking Headlines and Video Reports on World, U.S. and Local Angles |
| abcnews.go.com | notícias | = | ABC News - Breaking News, Latest News and Videos |
| usatoday.com | notícias | = | USA TODAY - Breaking News and Latest News Today |
| time.com | notícias | = | TIME / Current & Breaking News / National & World Updates |
| euronews.com | notícias | = | Latest breaking news available as free video on demand / Euronews |
| ikea.com | compras só olhando | = | Hej! Welcome to IKEA Global |
| target.com | compras só olhando | = | Target : Expect More. Pay Less. |
| newegg.com | compras só olhando | = | PC Parts, Computers, Workstations & AI PCs / Newegg |
| walmart.com | compras só olhando | = | Walmart / Save Money. Live better. |
| etsy.com | compras só olhando | = | Etsy Brazil - Shop for handmade, vintage, custom, and unique gifts for everyone |
| ebay.com | compras só olhando | = | Electronics, Cars, Fashion, Collectibles & More / eBay |
| youtube.com | vídeo | = | YouTube |
| vimeo.com | vídeo | = |  |
| twitch.tv | vídeo | = | Twitch |
| dailymotion.com | vídeo | = | Dailymotion – Social video |
| ted.com | vídeo | = | TED: Ideas change everything |
| wikipedia.org | referência | = | Wikipedia |
| britannica.com | referência | = | Encyclopedia Britannica / Britannica |
| merriam-webster.com | referência | = | Merriam-Webster: America's Most Trusted Dictionary |
| dictionary.com | referência | = | Meanings & Definitions of English Words / Dictionary.com |
| nationalgeographic.com | referência | = | National Geographic |
| smithsonianmag.com | referência | = | Smithsonian Magazine: Explore History, Science, Arts & Culture |
| howstuffworks.com | referência | = | HowStuffWorks - Learn How Everything Works! |
| khanacademy.org | referência | = | Khan Academy / Free Online Courses, Lessons & Practice |
| worldhistory.org | referência | = | World History Encyclopedia |
| weather.com | clima e mapas | = | National and Local Weather Radar, Daily Forecast, Hurricane and information from |
| accuweather.com | clima e mapas | = | Local, National, & Global Daily Weather Forecast / AccuWeather |
| openstreetmap.org | clima e mapas | = | OpenStreetMap |
| wunderground.com | clima e mapas | = | Local Weather Forecast, News and Conditions / Weather Underground |
| windy.com | clima e mapas | = | Windy: Wind map & weather forecast |
| espn.com | esportes | = | ESPN Brasil - Tudo Pelo Esporte |
| bleacherreport.com | esportes | = | Bleacher Report / Fans Make It Sports / Sports. Highlights. News. Now. |
| skysports.com | esportes | = | Sky Sports - Sports News, Transfers, Scores / Watch Live Sport |
| nhl.com | esportes | = | Official Site of the National Hockey League / NHL.com |
| fifa.com | esportes | = | FIFA / The Home of Football |
| nbcsports.com | esportes | = | NBC Sports - news, scores, stats, rumors, videos, and more |
| cbssports.com | esportes | = | CBS Sports / News, live scores, schedules, Fantasy, and more |
| allrecipes.com | receitas e casa | = | Allrecipes / Recipes, How-Tos, Videos and More |
| bbcgoodfood.com | receitas e casa | = | Good Food / Recipes and cooking tips / Good Food |
| simplyrecipes.com | receitas e casa | = | Simply Recipes - Less Stress. More Joy |
| seriouseats.com | receitas e casa | = | Serious Eats: Good Cooks Know How. Great Cooks Know Why. |
| tasteofhome.com | receitas e casa | = | Taste of Home: Find Recipes, Appetizers, Desserts, Holiday Recipes & Healthy Coo |
| familyhandyman.com | receitas e casa | = | The Family Handyman / Do it Yourself Home Improvement: Home Repair |
| bhg.com | receitas e casa | = | Better Homes & Gardens: Fresh Takes on Home, Garden & Food |
| usa.gov | serviços públicos | = | Making government services easier to find / USAGov |
| gov.uk | serviços públicos | = | Welcome to GOV.UK |
| who.int | serviços públicos | = | World Health Organization (WHO) |
| europa.eu | serviços públicos | = | Your gateway to the EU, News, Highlights / European Union |
| un.org | serviços públicos | = | Welcome to the United Nations |
| canada.ca | serviços públicos | = | Canada.ca |
| guinness.com | conteúdo adulto | = | (título não anotado) |
| pornhub.com | conteúdo adulto | = | (título não anotado) |
| xvideos.com | conteúdo adulto | = | (título não anotado) |

## Estados Unidos

| Site | Tipo | Abriu em | Título da página |
|---|---|---|---|
| politico.com | notícias | = | Politics, Policy, Political News - POLITICO |
| washingtonpost.com | notícias | = | The Washington Post - Breaking news and latest headlines, U.S. news, world news, |
| cnn.com | notícias | = | Breaking News, Latest News and Videos / CNN |
| foxnews.com | notícias | = | Fox News - Breaking News Updates / Latest News Headlines / Photos & News Videos |
| nbcnews.com | notícias | = | NBC News - Breaking Headlines and Video Reports on World, U.S. and Local Angles |
| cbsnews.com | notícias | = | CBS News / Breaking News, Top Stories & Exclusive Coverage |
| abcnews.go.com | notícias | = | ABC News - Breaking News, Latest News and Videos |
| usatoday.com | notícias | = | USA TODAY - Breaking News and Latest News Today |
| npr.org | notícias | = | NPR - Breaking News, Analysis, Music, Arts & Podcasts : NPR |
| apnews.com | notícias | = | Associated Press News: Breaking News, Latest Headlines and Videos / AP News |
| latimes.com | notícias | = | News from California, across the nation and world - Los Angeles Times |
| newsweek.com | notícias | = | Newsweek - Latest Breaking News, US, World, Politics, Business, Tech and Videos. |
| amazon.com | compras só olhando | = | Amazon.com. Spend less. Smile more. |
| walmart.com | compras só olhando | = | Walmart / Save Money. Live better. |
| target.com | compras só olhando | = | Target : Expect More. Pay Less. |
| costco.com | compras só olhando | = | Welcome to Costco Wholesale |
| ebay.com | compras só olhando | = | Electronics, Cars, Fashion, Collectibles & More / eBay |
| overstock.com | compras só olhando | = | Shop Overstock for Furniture, Rugs & Stylish Outdoor Living. |
| youtube.com | vídeo | = | YouTube |
| pbs.org | vídeo | = | PBS: Public Broadcasting Service |
| ted.com | vídeo | = | TED: Ideas change everything |
| twitch.tv | vídeo | = | Twitch |
| vimeo.com | vídeo | = |  |
| wikipedia.org | referência | = | Wikipedia |
| britannica.com | referência | = | Encyclopedia Britannica / Britannica |
| merriam-webster.com | referência | = | Merriam-Webster: America's Most Trusted Dictionary |
| worldhistory.org | referência | = | World History Encyclopedia |
| nationalgeographic.com | referência | = | National Geographic |
| smithsonianmag.com | referência | = | Smithsonian Magazine: Explore History, Science, Arts & Culture |
| howstuffworks.com | referência | = | HowStuffWorks - Learn How Everything Works! |
| khanacademy.org | referência | = | Khan Academy / Free Online Courses, Lessons & Practice |
| archives.gov | referência | = | National Archives / Home |
| weather.com | clima e mapas | = | National and Local Weather Radar, Daily Forecast, Hurricane and information from |
| weather.gov | clima e mapas | = | National Weather Service |
| accuweather.com | clima e mapas | = | Local, National, & Global Daily Weather Forecast / AccuWeather |
| mapquest.com | clima e mapas | = | Official MapQuest - Maps, Driving Directions, Live Traffic |
| openstreetmap.org | clima e mapas | = | OpenStreetMap |
| sportingnews.com | esportes | = | Sporting News - NFL / NBA / MLB / NCAA / Boxing / Soccer / NASCAR |
| nfl.com | esportes | = | NFL International Homepage / NFL.com Official Site of the National Football Leag |
| nbcsports.com | esportes | = | NBC Sports - news, scores, stats, rumors, videos, and more |
| mlb.com | esportes | = | MLB.com / The Official Site of Major League Baseball |
| nhl.com | esportes | = | Official Site of the National Hockey League / NHL.com |
| cbssports.com | esportes | = | CBS Sports / News, live scores, schedules, Fantasy, and more |
| foxsports.com | esportes | = | FOX Sports News, Scores, Schedules, Odds, Shows, Streams & Videos / FOX Sports |
| allrecipes.com | receitas e casa | = | Allrecipes / Recipes, How-Tos, Videos and More |
| delish.com | receitas e casa | = | Recipes, Party Food, Cooking Guides, Dinner Ideas - Delish.com |
| epicurious.com | receitas e casa | = | Epicurious – Recipes, Menu Ideas, Videos & Cooking Tips / Epicurious |
| tasteofhome.com | receitas e casa | = | Taste of Home: Find Recipes, Appetizers, Desserts, Holiday Recipes & Healthy Coo |
| seriouseats.com | receitas e casa | = | Serious Eats: Good Cooks Know How. Great Cooks Know Why. |
| bhg.com | receitas e casa | = | Better Homes & Gardens: Fresh Takes on Home, Garden & Food |
| familyhandyman.com | receitas e casa | = | The Family Handyman / Do it Yourself Home Improvement: Home Repair |
| usa.gov | serviços públicos | = | Making government services easier to find / USAGov |
| irs.gov | serviços públicos | = | Internal Revenue Service / An official website of the United States government |
| usps.com | serviços públicos | = | Welcome / USPS |
| cdc.gov | serviços públicos | = | Centers for Disease Control and Prevention / CDC |
| nasa.gov | serviços públicos | = | NASA |
| ssa.gov | serviços públicos | = | The United States Social Security Administration |
| pornhub.com | conteúdo adulto | = | (título não anotado) |
| jackdaniels.com | conteúdo adulto | = | (título não anotado) |
| xhamster.com | conteúdo adulto | = | (título não anotado) |

## Brasil

| Site | Tipo | Abriu em | Título da página |
|---|---|---|---|
| g1.globo.com | notícias | = | g1 - O portal de notícias da Globo |
| uol.com.br | notícias | = | UOL - Seu universo online |
| folha.uol.com.br | notícias | = | Notícias de hoje do Brasil e do Mundo / Folha de S.Paulo |
| estadao.com.br | notícias | = | Estadão / As Últimas Notícias do Brasil e do Mundo - Estadão |
| oglobo.globo.com | notícias | = | O GLOBO / Confira as principais notícias do Brasil e do mundo |
| cnnbrasil.com.br | notícias | = | CNN Brasil / Notícias Ao Vivo do Brasil e do Mundo |
| r7.com | notícias | = | R7 - Notícias do Dia no Brasil e no Mundo |
| terra.com.br | notícias | = | Terra - Seu Portal de Notícias, Diversão, Esportes e Vida e Estilo |
| metropoles.com | notícias | = | Metrópoles / O seu portal de notícias |
| correiobraziliense.com.br | notícias | = | Correio Braziliense: notícias, análises e vídeos do DF, do Brasil e do mundo |
| gazetadopovo.com.br | notícias | = | Gazeta do Povo / Últimas notícias do Brasil e do Mundo |
| agenciabrasil.ebc.com.br | notícias | = | Agência Brasil / Últimas notícias do Brasil e do mundo |
| kabum.com.br | compras só olhando | = | KaBuM! / Ofertas em Tech e Gamer? Só se for no KaBuM! |
| americanas.com.br | compras só olhando | = | Americanas / Black Friday 2026 com até 80% de desconto |
| casasbahia.com.br | compras só olhando | = | Casas Bahia / Cupom de 10%, 15% e 20% de desconto |
| mercadolivre.com.br | compras só olhando | = | Mercado Livre Brasil - Frete Grátis no mesmo dia |
| amazon.com.br | compras só olhando | = | Amazon.com.br / Tudo pra você, de A a Z. |
| renner.com.br | compras só olhando | = | Renner |
| youtube.com | vídeo | = | YouTube |
| globoplay.globo.com | vídeo | = | Globoplay / Assista online aos programas da Globo |
| twitch.tv | vídeo | = | Twitch |
| vimeo.com | vídeo | = |  |
| tvcultura.com.br | vídeo | cultura.uol.com.br | TV Cultura |
| pt.wikipedia.org | referência | = | Wikipédia, a enciclopédia livre |
| brasilescola.uol.com.br | referência | = | Brasil Escola - O maior portal de educação do Brasil |
| infoescola.com | referência | = | InfoEscola - Navegando e Aprendendo - InfoEscola |
| significados.com.br | referência | = | Significados |
| dicio.com.br | referência | = | Dicio - Dicionário Online de Português |
| mundoeducacao.uol.com.br | referência | = | Mundo Educação – Educação, Vestibular, ENEM, Trabalhos Escolares. |
| todamateria.com.br | referência | = | Conteúdos Escolares - Toda Matéria |
| historiadomundo.com.br | referência | = | História do mundo - A História da Humanidade a um Clique |
| ibge.gov.br | referência | = | IBGE / Portal do IBGE / IBGE |
| climatempo.com.br | clima e mapas | = | Climatempo: Clima e Previsão do Tempo sempre atualizados |
| tempo.com | clima e mapas | = | Tempo — Move money at internet speed / Payments blockchain |
| inmet.gov.br | clima e mapas | gov.br | meteorologia — Ministério da Agricultura e Pecuária |
| cptec.inpe.br | clima e mapas | = | HOMEPAGE CPTEC - 2025 |
| openstreetmap.org | clima e mapas | = | OpenStreetMap |
| ge.globo.com | esportes | = | ge.globo - É esporte sempre |
| espn.com.br | esportes | = | ESPN Brasil - Tudo Pelo Esporte |
| lance.com.br | esportes | = | LANCE! Notícias e resultados de futebol e outros esportes |
| cbf.com.br | esportes | = | Inicio - Confederação Brasileira de Futebol |
| gazetaesportiva.com | esportes | = | Gazeta Esportiva - Muito além dos 90 minutos |
| trivela.com.br | esportes | = | Trivela - Futebol brasileiro e internacional com o olhar Trivela |
| cbv.com.br | esportes | = | CBV - Confederação Brasileira de Voleibol |
| tudogostoso.com.br | receitas e casa | = | TudoGostoso: as receitas que todo mundo faz |
| receitasnestle.com.br | receitas e casa | = | Receitas inspiradoras e inesquecíveis / Receitas Nestlé |
| panelinha.com.br | receitas e casa | = | Panelinha - Receitas que funcionam |
| receitasdemae.com.br | receitas e casa | = | Receitas de Mãe / Receitas de Mãe |
| casaeconstrucao.org | receitas e casa | = | Doce Obra |
| casavogue.globo.com | receitas e casa | = | Casa Vogue |
| guiadacozinha.com.br | receitas e casa | = | Pagina principal - Guia da cozinha - Guia da Cozinha |
| gov.br | serviços públicos | = | GOV.BR |
| receita.fazenda.gov.br | serviços públicos | gov.br | Receita Federal — Receita Federal |
| detran.sp.gov.br | serviços públicos | = | Portal - Detran-SP |
| correios.com.br | serviços públicos | = | Correios |
| saude.gov.br | serviços públicos | gov.br | Ministério da Saúde |
| anvisa.gov.br | serviços públicos | gov.br | Português (Brasil) |
| xvideos.com | conteúdo adulto | = | (título não anotado) |
| heineken.com.br | conteúdo adulto | = | (título não anotado) |
| redtube.com | conteúdo adulto | = | (título não anotado) |

## Reino Unido

| Site | Tipo | Abriu em | Título da página |
|---|---|---|---|
| bbc.co.uk | notícias | = | BBC Home / Breaking News, World News, US News, Sports, Business, Innovation, Cli |
| theguardian.com | notícias | = | Latest news, sport and opinion from the Guardian |
| inews.co.uk | notícias | = | The i Paper - Impartial news & intelligent debate |
| independent.co.uk | notícias | = | News / The Independent / Today's headlines and latest breaking news |
| gbnews.com | notícias | = | Home / GB News |
| dailymail.co.uk | notícias | = | US Home / Daily Mail Online |
| mirror.co.uk | notícias | = | The Mirror: The Heart of Britain |
| standard.co.uk | notícias | = | London news, sport and culture / The Standard / London Evening Standard / The Lo |
| itv.com | notícias | = | ITVX - The Streaming Home For All Of ITV And So Much More! |
| channel4.com | notícias | = | Channel 4 / Stream & Watch Live TV |
| metro.co.uk | notícias | = | Metro.co.uk: News, Sport, Showbiz, Celebrities from Metro |
| express.co.uk | notícias | = | Latest UK and World News, Sport and Comment / Express.co.uk |
| asda.com | compras só olhando | = | Online Food Shopping - ASDA Groceries |
| johnlewis.com | compras só olhando | = | John Lewis & Partners / Never Knowingly Undersold |
| marksandspencer.com | compras só olhando | = | M&S / Marks & Spencer / Fashion, Home, Beauty, Food & Gifts |
| wickes.co.uk | compras só olhando | = | Geographic Restriction |
| sainsburys.co.uk | compras só olhando | = | Sainsbury's |
| next.co.uk | compras só olhando | = | Next Official Site: Online Fashion, Kids Clothes & Homeware |
| youtube.com | vídeo | = | YouTube |
| vimeo.com | vídeo | = |  |
| itvx.com | vídeo | itv.com | ITVX - The Streaming Home For All Of ITV And So Much More! |
| ted.com | vídeo | = | TED: Ideas change everything |
| twitch.tv | vídeo | = | Twitch |
| wikipedia.org | referência | = | Wikipedia |
| britannica.com | referência | = | Encyclopedia Britannica / Britannica |
| britishmuseum.org | referência | = | British Museum |
| oxfordlearnersdictionaries.com | referência | = | Oxford Learner's Dictionaries / Find definitions, translations, and grammar expl |
| vocabulary.com | referência | = | Vocabulary.com - Learn Words - English Dictionary |
| nhs.uk | referência | = | NHS website for England - NHS |
| nationalgeographic.com | referência | = | National Geographic |
| historic-uk.com | referência | = | Historic UK - The History Magazine & Heritage Accommodation Guide |
| bl.uk | referência | = | The British Library - the national Library of the UK |
| metoffice.gov.uk | clima e mapas | = | Weather and climate change - Met Office |
| weatheronline.co.uk | clima e mapas | = | Weather Online UK - current weather and weather forecast worldwide |
| accuweather.com | clima e mapas | = | Local, National, & Global Daily Weather Forecast / AccuWeather |
| openstreetmap.org | clima e mapas | = | OpenStreetMap |
| nationalrail.co.uk | clima e mapas | = | The official source for trains in Great Britain / National Rail |
| sportinglife.com | esportes | = | Horse Racing Tips & Results / Football Scores & News - Sporting Life |
| skysports.com | esportes | = | Sky Sports - Sports News, Transfers, Scores / Watch Live Sport |
| premierleague.com | esportes | = | Premier League Football News, Fixtures, Scores & Results |
| thefa.com | esportes | = | The website for the English Football Association, Emirates FA Cup and England fo |
| wimbledon.com | esportes | = | The Championships, Wimbledon - Official Website by IBM |
| britishcycling.org.uk | esportes | = | Home - British Cycling |
| lta.org.uk | esportes | = | The Official Home of Tennis For Britain / LTA |
| bbcgoodfood.com | receitas e casa | = | Good Food / Recipes and cooking tips / Good Food |
| jamieoliver.com | receitas e casa | = | Jamie Oliver / Official website for recipes, books, TV shows and restaurants |
| deliaonline.com | receitas e casa | = | Delia Smith Recipes, Cooking Tips & Kitchen Advice / Delia Online |
| olivemagazine.com | receitas e casa | = | olive Magazine Recipes and Travel and Restaurant Tips / olivemagazine |
| countryliving.com | receitas e casa | = | Country Decor, Craft Ideas, Comfort Food, and Antique Appraisals - Country Livin |
| housebeautiful.com | receitas e casa | = | Home Decorating Ideas, Kitchen Designs, Paint Colors - House Beautiful |
| goodhousekeeping.com | receitas e casa | = | Good Housekeeping: Trusted Home Advice, Product Reviews & Recipes |
| gov.uk | serviços públicos | = | Welcome to GOV.UK |
| citizensadvice.org.uk | serviços públicos | = | Citizens Advice |
| royalmail.com | serviços públicos | = | Home │ Royal Mail Group Ltd |
| ons.gov.uk | serviços públicos | = | Home - Office for National Statistics |
| parliament.uk | serviços públicos | = | UK Parliament |
| fca.org.uk | serviços públicos | = | Financial Conduct Authority / FCA |
| guinness.com | conteúdo adulto | = | (título não anotado) |
| pornhub.com | conteúdo adulto | = | (título não anotado) |
| redtube.com | conteúdo adulto | = | (título não anotado) |

## Canadá

| Site | Tipo | Abriu em | Título da página |
|---|---|---|---|
| cbc.ca | notícias | = | CBC.ca - watch, listen, and discover with Canada's Public Broadcaster |
| ctvnews.ca | notícias | = | CTV News – Breaking News and Video, Canada News Today |
| globalnews.ca | notícias | = | Global News / Breaking, Latest News and Video for Canada |
| theglobeandmail.com | notícias | = | The Globe and Mail: Canadian, World, Politics and Business News & Analysis |
| thestar.com | notícias | = | Breaking News - Headlines & Top Stories / The Star |
| nationalpost.com | notícias | = | National Post: Canadian and World News, Stories & Headlines |
| cp24.com | notícias | = | CP24 – Toronto Breaking News, Live Updates, Weather and Traffic Today |
| montrealgazette.com | notícias | = | Montreal Gazette / Montreal News, Stories and Headlines |
| lapresse.ca | notícias | = | LaPresse.ca / Actualités et Infos au Québec et dans le monde |
| tvanouvelles.ca | notícias | = | TVA Nouvelles / L’actualité de dernière heure en temps réel |
| vancouversun.com | notícias | = | Home / Vancouver Sun |
| ottawacitizen.com | notícias | = | Home / Ottawa Citizen |
| canadiantire.ca | compras só olhando | = | Shop Canada’s Top Department Store Online & at 500+ Locations / Canadian Tire |
| sportchek.ca | compras só olhando | = | Canada's Clothing, Shoes & Sporting Gear Retailer / Shop Jackets & Apparel, Shoe |
| costco.ca | compras só olhando | = | Welcome to Costco Wholesale |
| thebrick.com | compras só olhando | = | Furniture Store, Mattresses & Appliances - The Brick |
| londondrugs.com | compras só olhando | = | London Drugs / 100% Canadian Owned Retail Store |
| indigo.ca | compras só olhando | = | Indigo - Chapters - Coles / Canada's Biggest Bookstore |
| youtube.com | vídeo | = | YouTube |
| vimeo.com | vídeo | = |  |
| tou.tv | vídeo | = | ICI TOU.TV / Regardez vos séries, films et documentaires préférés |
| ici.radio-canada.ca | vídeo | = | Radio-Canada / Information, radio, télé, sports, art |
| twitch.tv | vídeo | = | Twitch |
| wikipedia.org | referência | = | Wikipedia |
| thecanadianencyclopedia.ca | referência | = | Home / The Canadian Encyclopedia |
| britannica.com | referência | = | Encyclopedia Britannica / Britannica |
| canadiangeographic.ca | referência | = | Canadian Geographic |
| statcan.gc.ca | referência | = | Statistics Canada: Canada's national statistical agency / Statistique Canada : O |
| nationalgeographic.com | referência | = | National Geographic |
| historymuseum.ca | referência | = | Canadian Museum of History |
| pc.gc.ca | referência | = | Parcs Canada / Parks Canada |
| dictionary.com | referência | = | Meanings & Definitions of English Words / Dictionary.com |
| weather.gc.ca | clima e mapas | = | Weather Information - Environment Canada |
| theweathernetwork.com | clima e mapas | = | The Weather Network: Weather forecasts, maps, news and videos |
| accuweather.com | clima e mapas | = | Local, National, & Global Daily Weather Forecast / AccuWeather |
| openstreetmap.org | clima e mapas | = | OpenStreetMap |
| meteomedia.com | clima e mapas | = | MétéoMédia: Météo actuelle |
| tsn.ca | esportes | = | TSN - Canada's Sports Leader |
| sportsnet.ca | esportes | = | News, Scores and Live Streaming - Sportsnet.ca |
| nhl.com | esportes | = | Official Site of the National Hockey League / NHL.com |
| cfl.ca | esportes | = | cfl.ca - Official site of the Canadian Football League |
| mlb.com | esportes | = | MLB.com / The Official Site of Major League Baseball |
| mlssoccer.com | esportes | = | MLSsoccer.com - The Official Site of Major League Soccer |
| olympic.ca | esportes | = | Home - Team Canada |
| allrecipes.com | receitas e casa | = | Allrecipes / Recipes, How-Tos, Videos and More |
| ricardocuisine.com | receitas e casa | = | Ricardo Cuisine : Recettes, Idées de Menus, Plan Repas & Vidéos |
| bhg.com | receitas e casa | = | Better Homes & Gardens: Fresh Takes on Home, Garden & Food |
| tasteofhome.com | receitas e casa | = | Taste of Home: Find Recipes, Appetizers, Desserts, Holiday Recipes & Healthy Coo |
| canadianliving.com | receitas e casa | = | Recipes and Lifestyle for Canadian Women / Canadian Living |
| seriouseats.com | receitas e casa | = | Serious Eats: Good Cooks Know How. Great Cooks Know Why. |
| familyhandyman.com | receitas e casa | = | The Family Handyman / Do it Yourself Home Improvement: Home Repair |
| canada.ca | serviços públicos | = | Canada.ca |
| elections.ca | serviços públicos | = | Elections Canada - Élections Canada |
| canadapost-postescanada.ca | serviços públicos | = | Mailing and shipping for Personal and Business / Canada Post |
| toronto.ca | serviços públicos | = | City of Toronto |
| travel.gc.ca | serviços públicos | = | Travel and tourism |
| ontario.ca | serviços públicos | = | Government of Ontario / ontario.ca |
| guinness.com | conteúdo adulto | = | (título não anotado) |
| pornhub.com | conteúdo adulto | = | (título não anotado) |
| youporn.com | conteúdo adulto | = | (título não anotado) |

## Portugal

| Site | Tipo | Abriu em | Título da página |
|---|---|---|---|
| publico.pt | notícias | = | PÚBLICO – Abrir portas onde se erguem muros |
| expresso.pt | notícias | = | Expresso / Liberdade para pensar |
| observador.pt | notícias | = | Observador – Notícias, Opinião, Especiais, Explicadores e Newsletters |
| jn.pt | notícias | = | Jornal de Notícias |
| dn.pt | notícias | = | Diário de Notícias |
| sapo.pt | notícias | = | SAPO – Última Hora e Notícias de Hoje atualizadas ao minuto |
| rtp.pt | notícias | = | RTP - Rádio e Televisão de Portugal |
| sicnoticias.pt | notícias | = | SIC Notícias / tv • web • app |
| cmjornal.pt | notícias | = | Correio da Manhã: Portugal, Mundo, Sociedade, Cultura. Classificados |
| noticiasaominuto.com | notícias | = | Notícias ao Minuto - Última hora |
| tsf.pt | notícias | = | TSF Rádio Notícias |
| lusa.pt | notícias | = | LUSA: Notícias do Dia |
| auchan.pt | compras só olhando | = | Auchan Online / O seu supermercado online |
| conforama.pt | compras só olhando | = | Sofás, colchões, móveis, decoração e electrodomésticos - Conforama |
| kuantokusta.pt | compras só olhando | = | KuantoKusta / Comparador de Preços e Compras Online |
| continente.pt | compras só olhando | = | Continente Online / O seu supermercado online |
| ikea.com | compras só olhando | = | Hej! Welcome to IKEA Global |
| elcorteingles.pt | compras só olhando | = | El Corte Inglés: As melhores marcas aos melhores preços |
| youtube.com | vídeo | = | YouTube |
| vimeo.com | vídeo | = |  |
| ted.com | vídeo | = | TED: Ideas change everything |
| twitch.tv | vídeo | = | Twitch |
| dailymotion.com | vídeo | = | Dailymotion |
| pt.wikipedia.org | referência | = | Wikipédia, a enciclopédia livre |
| infopedia.pt | referência | = | Dicionários infopédia da Porto Editora |
| dicionario.priberam.org | referência | = | Dicionário Priberam da Língua Portuguesa |
| ciberduvidas.iscte-iul.pt | referência | = | Início - Ciberdúvidas da Língua Portuguesa |
| ensina.rtp.pt | referência | = | RTP Ensina |
| arquivo.pt | referência | = | Arquivo.pt - pesquise páginas do passado! |
| ine.pt | referência | = | Instituto Nacional de Estatística (INE) - Estatísticas oficiais de Portugal |
| turismodeportugal.pt | referência | = | Turismo de Portugal |
| museusemonumentos.pt | referência | = | MUSEUS E MONUMENTOS |
| ipma.pt | clima e mapas | = | Instituto Português do Mar e da Atmosfera |
| windy.com | clima e mapas | = | Windy: Mapa de vento e previsão |
| tempo.pt | clima e mapas | = | O Tempo para 14 dias - Meteored Portugal |
| openstreetmap.org | clima e mapas | = | OpenStreetMap |
| infraestruturasdeportugal.pt | clima e mapas | = | Início / Infraestruturas de Portugal |
| abola.pt | esportes | = | Notícias desportivas & mais lidas / A Bola |
| record.pt | esportes | = | Record: Tudo sobre desporto. Futebol, mercado, modalidades, resultados e classif |
| ojogo.pt | esportes | = | O Jogo |
| slbenfica.pt | esportes | = | Site Oficial do Sport Lisboa e Benfica - SL Benfica |
| fpf.pt | esportes | = | Home - Bem-vindo à Federação Portuguesa de Futebol / FPF |
| sporttv.pt | esportes | = | direto à emoção / SPORT TV |
| fpc.pt | esportes | = | Fundação Portuguesa das Comunicações / Museu das Comunicações |
| pingodoce.pt | receitas e casa | = | Pingo Doce / O supermercado online dos produtos frescos |
| saborintenso.com | receitas e casa | = | SaborIntenso |
| teleculinaria.pt | receitas e casa | = | Receitas fáceis, rápidas e deliciosas - Teleculinária |
| pt.petitchef.com | receitas e casa | = | Petitchef : Receitas fáceis e saborosas |
| tudoreceitas.com | receitas e casa | = | Receitas de cozinha. Milhares de receitas fáceis |
| casa.sapo.pt | receitas e casa | = | CASA SAPO - Portal Nacional de Imobiliário |
| deco.proteste.pt | receitas e casa | = | DECO PROteste Saber é poder - Defesa do consumidor |
| portugal.gov.pt | serviços públicos | = | XXV Governo Constitucional |
| eportugal.gov.pt | serviços públicos | gov.pt | gov.pt |
| ctt.pt | serviços públicos | = | CTT Particulares, Empresas e Grupo CTT |
| dgs.pt | serviços públicos | = | Direção-Geral da Saúde |
| portaldasfinancas.gov.pt | serviços públicos | = | Portal das Finanças |
| seg-social.pt | serviços públicos | = | Segurança Social Direta |
| sagres.pt | conteúdo adulto | = | (título não anotado) |
| xvideos.com | conteúdo adulto | = | (título não anotado) |
| redtube.com | conteúdo adulto | = | (título não anotado) |

## Alemanha

| Site | Tipo | Abriu em | Título da página |
|---|---|---|---|
| tagesschau.de | notícias | = | tagesschau.de - die erste Adresse für Nachrichten und Information / tagesschau.d |
| spiegel.de | notícias | = | DER SPIEGEL / Online-Nachrichten |
| tagesspiegel.de | notícias | = | Aktuelle News: Nachrichten aus Berlin und der Welt |
| sueddeutsche.de | notícias | = | Aktuelle Nachrichten und Kommentare - SZ.de |
| faz.net | notícias | = | Aktuelle Nachrichten online - FAZ.NET |
| welt.de | notícias | = | WELT - Aktuelle Nachrichten, News, Hintergründe & Videos |
| focus.de | notícias | = | FOCUS online - Aktuelle Nachrichten |
| stern.de | notícias | = | Nachrichten, Hintergründe & Reportagen / STERN.de |
| n-tv.de | notícias | = | Nachrichten, aktuelle Schlagzeilen und Videos - n-tv.de |
| bild.de | notícias | = | Aktuelle Nachrichten / BILD.de |
| dw.com | notícias | = | News and current affairs from Germany and around the world |
| rbb24.de | notícias | = | rbb24 - Nachrichten aus Berlin und Brandenburg |
| otto.de | compras só olhando | = | OTTO - Mode, Möbel & Technik » Zum Online-Shop |
| tchibo.de | compras só olhando | = | Tchibo - Kaffee, Mode, Möbel, Mobilfunk & mehr |
| conrad.de | compras só olhando | = | Elektronik & Technik bei Conrad » Zum Online-Shop |
| obi.de | compras só olhando | = | OBI Baumarkt & Onlineshop - alles für Heim, Haus, Garten und Bau |
| idealo.de | compras só olhando | = | idealo – Die Nr. 1 im Preisvergleich |
| dm.de | compras só olhando | = | Bei dm-drogerie markt online einkaufen / dm |
| youtube.com | vídeo | = | YouTube |
| ardmediathek.de | vídeo | = | ARD Mediathek: Filme, Serien und Dokus online anschauen |
| zdf.de | vídeo | = | ZDF Streaming-Portal: Filme, Serien und Dokus online anschauen |
| arte.tv | vídeo | = | ARTE Mediathek / Viel mehr als TV |
| twitch.tv | vídeo | = | Twitch |
| de.wikipedia.org | referência | = | Wikipedia – Die freie Enzyklopädie |
| duden.de | referência | = | Duden / Sprache sagt alles. |
| dwds.de | referência | = | Digitales Wörterbuch der deutschen Sprache |
| leo.org | referência | = | LEO.org - Ihr Sprachangebot im Web |
| planet-wissen.de | referência | = | Planet Wissen |
| geo.de | referência | = | Reisen, Wissen, Fotografie: Das neue Bild der Erde - [GEO] |
| bpb.de | referência | = | Bundeszentrale für politische Bildung / Startseite / bpb.de |
| destatis.de | referência | = | Startseite - Statistisches Bundesamt |
| wissen.de | referência | = | wissen.de - Wissenstests, Lexikon, Ratgeber & Lernen / wissen.de |
| dwd.de | clima e mapas | = | Wetter und Klima - Deutscher Wetterdienst - Startseite |
| wetter.com | clima e mapas | = | Wetter, Wettervorhersage & Wetterbericht / wetter.com |
| wetteronline.de | clima e mapas | = | Wetter aktuell, Wettervorhersage und Wetterbericht - WetterOnline |
| openstreetmap.org | clima e mapas | = | OpenStreetMap |
| bahn.de | clima e mapas | = | DB Fahrplan, Auskunft, Tickets, informieren und buchen - Deutsche Bahn |
| kicker.de | esportes | = | Sportnachrichten / Alle Fußball & Sport News / Live-Ticker & Ergebnisse - kicker |
| sportschau.de | esportes | = | Sportschau - Sport-News, Live-Ticker, Videos, Ergebnisse und Tabellen / sportsch |
| dfb.de | esportes | = | Deutscher Fußball-Bund: Offizielle Webseite des DFB |
| bundesliga.com | esportes | = | Bundesliga / official website |
| transfermarkt.de | esportes | = | Fußball-Transfers, Gerüchte, Marktwerte und News / Transfermarkt |
| sport1.de | esportes | = | SPORT1 - Aktuelle Sportnachrichten, News, Liveticker & Ergebnisse |
| dosb.de | esportes | = | DOSB: Wir bewegen den Sport. Weil Sport alle(s) bewegen kann. |
| chefkoch.de | receitas e casa | = | Chefkoch – 380.000 Rezepte fürs Kochen & Backen |
| lecker.de | receitas e casa | = | LECKER – 45.000 Profi-Rezepte / Kochen & Backen / LECKER |
| essen-und-trinken.de | receitas e casa | = | Rezepte: Kochen, Backen und Getränke - [ESSEN UND TRINKEN] |
| eatsmarter.de | receitas e casa | = | Gesunde Rezepte für jeden Tag / EAT SMARTER |
| brigitte.de | receitas e casa | = | BRIGITTE: Dein Leben. Dein Weg. / BRIGITTE.de |
| schoener-wohnen.de | receitas e casa | = | SCHÖNER WOHNEN: Wohnideen für ein besseres Zuhause - [SCHÖNER WOHNEN] |
| haus.de | receitas e casa | = | Startseite - DAS HAUS |
| bundestag.de | serviços públicos | = | Startseite - Deutscher Bundestag |
| bundesregierung.de | serviços públicos | = | Die Bundesregierung informiert / Startseite |
| deutschepost.de | serviços públicos | = | Deutsche Post – Die Post für Deutschland |
| elster.de | serviços públicos | = | ELSTER - Startseite |
| verbraucherzentrale.de | serviços públicos | = | Startseite / Verbraucherzentrale.de |
| rki.de | serviços públicos | = | RKI - Startseite |
| xhamster.com | conteúdo adulto | = | (título não anotado) |
| paulaner.de | conteúdo adulto | = | (título não anotado) |
| pornhub.com | conteúdo adulto | = | (título não anotado) |

## França

| Site | Tipo | Abriu em | Título da página |
|---|---|---|---|
| lemonde.fr | notícias | = | Le Monde.fr - Actualités et Infos en France et dans le monde |
| lefigaro.fr | notícias | = | Le Figaro - Actualité en direct et informations en continu |
| lci.fr | notícias | tf1info.fr | TF1 Info - Actualités du jour en direct : Actualité en France et à l'Internation |
| francetvinfo.fr | notícias | franceinfo.fr | franceinfo - Actualités en temps réel et info en direct |
| 20minutes.fr | notícias | = | 20 Minutes - Toute l’actualité en direct et les dernières infos en continu |
| midilibre.fr | notícias | = | Actualités et infos de Montpellier et sa région - À la une - midilibre.fr |
| ouest-france.fr | notícias | = | Ouest-France : toute l'actualité en direct, l'info en continu en France, dans le |
| bfmtv.com | notícias | = | Actualités en continu et info en direct et replay - BFM |
| franceinfo.fr | notícias | = | franceinfo - Actualités en temps réel et info en direct |
| tf1info.fr | notícias | = | TF1 Info - Actualités du jour en direct : Actualité en France et à l'Internation |
| lexpress.fr | notícias | = | Actualités Politique, Monde, Economie et Culture - L'Express |
| rfi.fr | notícias | = | RFI - Actualités, info, news en direct - Radio France Internationale |
| auchan.fr | compras só olhando | = | Auchan. Promos, infos drives et magasins, courses en ligne livrées à domicile. |
| ldlc.com | compras só olhando | = | LDLC - High-Tech Expérience |
| electrodepot.fr | compras só olhando | = | Électroménager pas cher, image son multimédia - Electro Dépôt |
| castorama.fr | compras só olhando | = | Bricolage, jardinage et aménagement de la maison / Castorama |
| carrefour.fr | compras só olhando | = | Carrefour : Magasins et Courses en ligne (Drive, Livraison à Domicile) - Carrefo |
| rueducommerce.fr | compras só olhando | = | Rue du Commerce - High-tech, jeux, électroménager et jardin |
| youtube.com | vídeo | = | YouTube |
| france.tv | vídeo | = | France TV - Replay et Direct tv des chaînes France Télévisions |
| arte.tv | vídeo | = | ARTE - La plateforme culturelle européenne / Direct, replay et + |
| dailymotion.com | vídeo | = | Dailymotion – Le réseau social vidéo |
| twitch.tv | vídeo | = | Twitch |
| fr.wikipedia.org | referência | = | Wikipédia, l'encyclopédie libre |
| larousse.fr | referência | = | Larousse.fr : encyclopédie et dictionnaires gratuits en ligne |
| lerobert.com | referência | = | Editions Le Robert : la référence en langues pour définir, traduire, corriger et |
| cnrtl.fr | referência | = | Page d'accueil / Portail lexical |
| insee.fr | referência | = | Accueil - Insee - Institut national de la statistique et des études économiques |
| linternaute.com | referência | = | Linternaute.com : Information, loisirs, culture et découvertes... |
| futura-sciences.com | referência | = | Futura, le média qui explore le monde |
| geo.fr | referência | = | Magazine photo, Voyage, Environnement, Histoire et Sciences |
| lumni.fr | referência | = | Lumni / Des vidéos, quiz et jeux gratuits pour réviser tes cours et progresser |
| meteofrance.com | clima e mapas | = | PREVISIONS METEO FRANCE - Site Officiel de Météo-France - Prévisions gratuites à |
| lachainemeteo.com | clima e mapas | = | Météo France : La meilleure info météo GRATUITE à 15 jours - La Chaîne Météo |
| meteo-paris.com | clima e mapas | = | Météo Paris 75000 – Prévisions à 15 jours fiables |
| openstreetmap.org | clima e mapas | = | OpenStreetMap |
| sncf-connect.com | clima e mapas | = | SNCF Connect : Réservez vos billets SNCF, bus et covoiturage |
| eurosport.fr | esportes | = | Sport infos, vidéos & résultats en direct - Eurosport |
| rmcsport.bfmtv.com | esportes | = | RMC Sport : l'actu du sport en direct et en continu |
| footmercato.net | esportes | = | Foot Mercato : Info Transferts Football - Actu Foot Transfert |
| ffr.fr | esportes | = | Fédération Française de Rugby - FFR |
| fff.fr | esportes | = | Fédération Française de Football (FFF) / Site Officiel |
| rolandgarros.com | esportes | = | Roland-Garros 2027 - Le site officiel |
| letour.fr | esportes | = | Site officiel du Tour de France 2027 |
| marmiton.org | receitas e casa | = | Marmiton : 78500 recettes de cuisine commentées et notées pour toutes les cuisin |
| 750g.com | receitas e casa | = | 750g.com : plus de 80 000 recettes de cuisine : entrées, plats, desserts, cockta |
| cuisineaz.com | receitas e casa | = | Recettes de cuisine : 94871 recettes recettes faciles, rapides, commentées et te |
| ricardocuisine.com | receitas e casa | = | Ricardo Cuisine : Recettes, Idées de Menus, Plan Repas & Vidéos |
| elle.fr | receitas e casa | = | Magazine ELLE : magazine feminin mode, beauté, cuisine - Elle |
| mamanpourlavie.com | receitas e casa | = | La référence sur les enfants et la famille / Mamanpourlavie.com |
| maisonapart.com | receitas e casa | = | MAP, regards croisés sur le design et les espaces |
| service-public.fr | serviços públicos | = | Accueil / Service Public |
| impots.gouv.fr | serviços públicos | = | Accueil impots.gouv.fr / impots.gouv.fr |
| laposte.fr | serviços públicos | = | Achetez des Timbres, Envoyez Courrier, Colis - La Poste |
| gouvernement.fr | serviços públicos | info.gouv.fr | Site officiel du Gouvernement / info.gouv.fr |
| senat.fr | serviços públicos | = | Sénat - Travaux parlementaires, sénateurs, Parlement / Sénat |
| vie-publique.fr | serviços públicos | = | Vie publique : au coeur du débat public |
| heineken.fr | conteúdo adulto | = | (título não anotado) |
| pornhub.com | conteúdo adulto | = | (título não anotado) |
| xvideos.com | conteúdo adulto | = | (título não anotado) |

## Espanha

| Site | Tipo | Abriu em | Título da página |
|---|---|---|---|
| elpais.com | notícias | = | EL PAÍS Edición América: el periódico global |
| elmundo.es | notícias | = | EL MUNDO - Diario online líder de información en español |
| abc.es | notícias | = | ABC - Últimas noticias de España y el mundo hoy |
| lavanguardia.com | notícias | = | Últimas noticias, actualidad y última hora en Catalunya, España y el mundo |
| elconfidencial.com | notícias | = | El Confidencial - El diario de los lectores influyentes |
| 20minutos.es | notícias | = | 20minutos.es / Diario abierto / Última hora, local, España y el mundo |
| rtve.es | notícias | = | Noticias de última hora, programas y series de televisión - RTVE.es |
| eldiario.es | notícias | = | elDiario.es - Noticias de actualidad - Periodismo a pesar de todo |
| elperiodico.com | notícias | = | El Periódico - Noticias y última hora de Catalunya, España y el mundo |
| europapress.es | notícias | = | Europa Press / Agencia de noticias privada líder en España |
| antena3.com | notícias | = | Antena 3 - La Televisión Líder en España / Noticias, Programas y Series |
| lasexta.com | notícias | = | laSexta - Noticias y programas de televisión en directo y online |
| elcorteingles.es | compras só olhando | = | El Corte Inglés: Comprar moda, electrónica, informática, libros online |
| alcampo.es | compras só olhando | = | Inicio - Alcampo - Haz tu compra online y recíbela dónde y cuando quieras |
| worten.es | compras só olhando | = | Worten.es / Tienda de Electrodomésticos y Electrónica |
| lidl.es | compras só olhando | = | Compra Online / Lidl |
| ikea.com | compras só olhando | = | Hej! Welcome to IKEA Global |
| mercadona.es | compras só olhando | = | Mercadona |
| youtube.com | vídeo | = | YouTube |
| ted.com | vídeo | = | TED: Ideas change everything |
| atresplayer.com | vídeo | = | atresplayer |
| dailymotion.com | vídeo | = | Dailymotion |
| twitch.tv | vídeo | = | Twitch |
| es.wikipedia.org | referência | = | Wikipedia, la enciclopedia libre |
| rae.es | referência | = | Inicio / Real Academia Española |
| fundeu.es | referência | = | Fundación del Español Urgente |
| wordreference.com | referência | = | English to French, Italian, German & Spanish Dictionary - WordReference.com |
| ine.es | referência | = | INE. Instituto Nacional de Estadística |
| muyinteresante.es | referência | = | MuyInteresante.com. Innovación, Tecno, Ciencia, Cultura, Salud |
| nationalgeographic.com.es | referência | = | National Geographic España - Web Oficial - Ciencia, naturaleza, historia y viaje |
| cultura.gob.es | referência | = | Portada de la web del Ministerio de Cultura / Ministerio de Cultura |
| bne.es | referência | = | Página de Inicio / BNE / Biblioteca Nacional de España |
| aemet.es | clima e mapas | = | Agencia Estatal de Meteorología - AEMET. Gobierno de España |
| eltiempo.es | clima e mapas | = | El Tiempo |
| tiempo.com | clima e mapas | = | El tiempo 14 días - Meteored España |
| openstreetmap.org | clima e mapas | = | OpenStreetMap |
| renfe.com | clima e mapas | = | Renfe / Billetes de tren Ave, Avlo al mejor precio sin comisiones |
| marca.com | esportes | = | MARCA - Diario online líder en información deportiva |
| as.com | esportes | = | Deportes en América en AS.com |
| mundodeportivo.com | esportes | = | Mundo Deportivo / Noticias deportivas: Fútbol, motor, tenis y más |
| sport.es | esportes | = | SPORT / Noticias del Barça, La Liga, fútbol y otros deportes |
| laliga.com | esportes | = | LALIGA official website / LALIGA |
| rfef.es | esportes | = | Portada / www.rfef.es |
| acb.com | esportes | = | Liga Endesa / acb.com |
| directoalpaladar.com | receitas e casa | = | Recetas de cocina, postres y gastronomía. Directo al Paladar (DAP) |
| pequerecetas.com | receitas e casa | = | Recetas de cocina fáciles para toda la familia - PequeRecetas |
| cocina-familiar.com | receitas e casa | = | Cocina Familiar / Recetas de Cocina Casera de Javier Romero |
| canalcocina.es | receitas e casa | = | Las mejores recetas y video recetas de cocina, cocineros y programas de televisi |
| hogarmania.com | receitas e casa | = | Hogarmania - Las mejores recetas e ideas para tu hogar |
| elmueble.com | receitas e casa | = | El Mueble - Revista de decoración |
| bonviveur.es | receitas e casa | = | Bon Viveur - Recetas de cocina fáciles y caseras |
| administracion.gob.es | serviços públicos | = | Punto de Acceso General / Inicio |
| agenciatributaria.es | serviços públicos | = | Agencia Tributaria: Inicio |
| correos.es | serviços públicos | = | Envía paquetes y cartas, sigue tu envío y más / Correos.es |
| sede.dgt.gob.es | serviços públicos | = | Sede Electrónica DGT - Sede Electrónica de la DGT. |
| sanidad.gob.es | serviços públicos | = | Ministerio de Sanidad |
| boe.es | serviços públicos | = | BOE.es - Agencia Estatal Boletín Oficial del Estado |
| estrellagalicia.es | conteúdo adulto | = | (título não anotado) |
| xvideos.com | conteúdo adulto | = | (título não anotado) |
| xhamster.com | conteúdo adulto | = | (título não anotado) |

## México

| Site | Tipo | Abriu em | Título da página |
|---|---|---|---|
| eluniversal.com.mx | notícias | = | El Universal / El periódico de México líder en noticias y clasificados |
| milenio.com | notícias | = | MILENIO / Noticias de hoy en México y el mundo al momento- Grupo Milenio |
| excelsior.com.mx | notícias | = | Excélsior / El periódico de la vida nacional |
| jornada.com.mx | notícias | = | La Jornada: noticias de México y el mundo |
| reforma.com | notícias | = | REFORMA / Periodismo independiente |
| elfinanciero.com.mx | notícias | = | El Financiero / Las noticias de finanzas, economía y política más importantes de |
| infobae.com | notícias | = | Infobae América - Infobae |
| televisa.com | notícias | = | Televisa / Sitio Oficial / Televisa |
| tvazteca.com | notícias | = | TV Azteca / TV En Vivo, Entretenimiento, Noticias y Deportes |
| nmas.com.mx | notícias | = | N+ Noticias: De México y el Mundo / N+ |
| proceso.com.mx | notícias | = | Proceso - Noticias |
| aristeguinoticias.com | notícias | = | Aristegui Noticias / Desde cualquier medio, periodismo en libertad |
| liverpool.com.mx | compras só olhando | = | Liverpool México / Envío gratis en todas tus compras |
| mercadolibre.com.mx | compras só olhando | = | Mercado Libre México - Envíos Gratis en el día |
| costco.com.mx | compras só olhando | = | Inicio / Costco México |
| elektra.com.mx | compras só olhando | = | Elektra, Tu Familia Vive Mejor |
| elpalaciodehierro.com | compras só olhando | = | Cyber Weekend en El Palacio de Hierro |
| walmart.com.mx | compras só olhando | = | Haz tus compras por internet / Walmart tienda en línea! |
| youtube.com | vídeo | = | YouTube |
| canalonce.mx | vídeo | = | Página Principal / Canal Once |
| twitch.tv | vídeo | = | Twitch |
| dailymotion.com | vídeo | = | Dailymotion |
| vimeo.com | vídeo | = |  |
| es.wikipedia.org | referência | = | Wikipedia, la enciclopedia libre |
| rae.es | referência | = | Inicio / Real Academia Española |
| inegi.org.mx | referência | = | Instituto Nacional de Estadística y Geografía (INEGI) |
| unam.mx | referência | = | UNAM / Portal UNAM |
| muyinteresante.com.mx | referência | = | MuyInteresante.com. Innovación, Tecno, Ciencia, Cultura, Salud |
| nationalgeographic.com.es | referência | = | National Geographic España - Web Oficial - Ciencia, naturaleza, historia y viaje |
| wordreference.com | referência | = | English to French, Italian, German & Spanish Dictionary - WordReference.com |
| inah.gob.mx | referência | = | Bienvenidos al INAH |
| cultura.gob.mx | referência | gob.mx | Secretaría de Cultura / Gobierno / gob.mx |
| smn.conagua.gob.mx | clima e mapas | = | Servicio Meteorológico Nacional |
| clima.com | clima e mapas | = | Pronóstico del tiempo en América / Clima |
| accuweather.com | clima e mapas | = | Pronóstico del tiempo por día local, nacional y global / AccuWeather |
| openstreetmap.org | clima e mapas | = | OpenStreetMap |
| tiempo.com | clima e mapas | = | El tiempo 14 días - Meteored España |
| mediotiempo.com | esportes | = | Mediotiempo / Líder en información deportiva en tiempo REAL en México - Mediotie |
| espn.com.mx | esportes | = | ESPN México - Lo Último del Mundo Deportivo |
| record.com.mx | esportes | = | Noticias deportivas y las historias más destacadas |
| tudn.com | esportes | = | TUDN: Liga MX, Fútbol, Boxeo, MLB, NFL, NBA y más / Deportes / TUDN |
| vavel.com | esportes | = | VAVEL.com - Live Sports |
| nfl.com | esportes | = | NFL International Homepage / NFL.com Official Site of the National Football Leag |
| mlb.com | esportes | = | MLB.com / The Official Site of Major League Baseball |
| recetasnestle.com.mx | receitas e casa | = | Encuentra aquí recetas de comida fáciles / Recetas Nestlé |
| kiwilimon.com | receitas e casa | = | Recetas de cocina |
| cocinadelirante.com | receitas e casa | = | CocinaDelirante |
| cocinafacil.com.mx | receitas e casa | = | Cocina Fácil |
| directoalpaladar.com.mx | receitas e casa | = | Directo al Paladar México |
| elmueble.com | receitas e casa | = | El Mueble - Revista de decoración |
| hogarmania.com | receitas e casa | = | Hogarmania - Las mejores recetas e ideas para tu hogar |
| gob.mx | serviços públicos | = | Portal Gob MX |
| sat.gob.mx | serviços públicos | = | Portal de Trámites y Servicios del SAT |
| correosdemexico.gob.mx | serviços públicos | gob.mx | Servicio Postal Mexicano / Gobierno / gob.mx |
| profeco.gob.mx | serviços públicos | gob.mx | Procuraduría Federal del Consumidor / Gobierno / gob.mx |
| conagua.gob.mx | serviços públicos | gob.mx | Comisión Nacional del Agua / Gobierno / gob.mx |
| cfe.mx | serviços públicos | = | Home |
| tecate.com | conteúdo adulto | = | (título não anotado) |
| xvideos.com | conteúdo adulto | = | (título não anotado) |
| redtube.com | conteúdo adulto | = | (título não anotado) |
