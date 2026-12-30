"""The suggested pieces of the styles added in December 2026, in the shape of fallback.WARDROBE.

(type, english name, turkish name, tags)  tags: f = womenswear only, hot / cold = temperature gates.
A style that only one section offers still has pieces for the other: an account can keep it after changing section.
"""

from __future__ import annotations

P = tuple[str, str, str, str]

MORE_PIECES: dict[str, dict[str, list[P]]] = {
    "clean": {
        "top": [("tshirt", "Fitted cotton tee", "Vücuda oturan pamuklu tişört", ""), ("knit", "Fine merino crewneck", "İnce merinos triko", "cold"),
                ("half_zip", "Fine half-zip knit", "İnce yarım fermuarlı triko", ""), ("bodysuit", "Square-neck bodysuit", "Kare yaka bodysuit", "f"),
                ("tank", "Ribbed tank top", "Fitilli atlet", "hot")],
        "bottom": [("trousers", "Straight pressed trousers", "Düz kesim ütülü pantolon", ""), ("jeans", "Straight clean-wash jeans", "Düz kesim sade jean", ""),
                   ("leggings", "High-waist leggings", "Yüksek bel tayt", "f"), ("tailored_shorts", "Tailored shorts", "Kumaş şort", "hot")],
        "one_piece": [("knit_dress", "Fitted knit midi dress", "Vücuda oturan triko midi elbise", "f")],
        "outer": [("coat", "Clean wool coat", "Sade yün kaban", "cold"), ("blazer", "Soft-shoulder blazer", "Yumuşak omuzlu blazer", ""),
                  ("trench", "Belted trench", "Kemerli trençkot", "")],
        "shoes": [("sneakers", "Plain leather sneakers", "Düz deri sneaker", ""), ("loafers", "Slim leather loafers", "İnce deri loafer", ""),
                  ("ballet_flats", "Leather ballet flats", "Deri babet", "f"), ("chelsea", "Slim Chelsea boots", "İnce Chelsea bot", "cold")],
        "accessory": [("watch", "Slim watch", "İnce saat", ""), ("earrings", "Small hoop earrings", "Küçük halka küpe", "f"),
                      ("shoulder_bag", "Slim shoulder bag", "İnce omuz çantası", "f"), ("tote", "Leather tote", "Deri büyük çanta", "")],
    },
    "stockholm": {
        "top": [("knit", "Lambswool crewneck", "Kuzu yünü triko", "cold"), ("tshirt", "Heavy cotton tee", "Kalın pamuklu tişört", ""),
                ("turtleneck", "Fine ribbed turtleneck", "İnce fitilli balıkçı yaka", "cold"), ("shirt", "Striped poplin shirt", "Çizgili poplin gömlek", "")],
        "bottom": [("jeans", "Straight ankle jeans", "Bilek boy düz jean", ""), ("wide_trousers", "Wide wool trousers", "Bol paça yün pantolon", ""),
                   ("maxi_skirt", "Satin maxi skirt", "Saten uzun etek", "f"), ("tailored_shorts", "Pleated long shorts", "Pileli uzun şort", "hot")],
        "one_piece": [("maxi_dress", "Straight maxi dress", "Düz kesim uzun elbise", "f")],
        "outer": [("coat", "Long wool coat", "Uzun yün kaban", "cold"), ("trench", "Oversized trench", "Oversize trençkot", ""),
                  ("leather_jacket", "Boxy leather jacket", "Kutu kesim deri ceket", "")],
        "shoes": [("sneakers", "Slim suede sneakers", "İnce tabanlı süet sneaker", ""), ("chelsea", "Leather Chelsea boots", "Deri Chelsea bot", "cold"),
                  ("ballet_flats", "Soft ballet flats", "Yumuşak babet", "f"), ("loafers", "Chunky loafers", "Kalın tabanlı loafer", "")],
        "accessory": [("scarf", "Oversized wool scarf", "Büyük yün atkı", "cold"), ("shoulder_bag", "Slouchy shoulder bag", "Yumuşak omuz çantası", ""),
                      ("sunglasses", "Slim oval sunglasses", "İnce oval gözlük", ""), ("beanie", "Short ribbed beanie", "Kısa fitilli bere", "cold")],
    },
    "downtown": {
        "top": [("tshirt", "Washed cotton tee", "Yıkanmış pamuklu tişört", ""), ("tank", "Ribbed tank", "Fitilli atlet", "hot"),
                ("turtleneck", "Slim turtleneck", "Dar balıkçı yaka", "cold"), ("lace_cami", "Lace-trim camisole", "Dantel kenarlı askılı üst", "f")],
        "bottom": [("jeans", "Straight washed jeans", "Yıkanmış düz jean", ""), ("baggy_jeans", "Loose low-rise jeans", "Düşük bel bol jean", ""),
                   ("mini_skirt", "Leather mini skirt", "Deri mini etek", "f"), ("wide_trousers", "Pinstripe wide trousers", "İnce çizgili bol pantolon", "")],
        "one_piece": [("slip_dress", "Satin slip dress", "Saten askılı elbise", "f")],
        "outer": [("leather_jacket", "Biker jacket", "Motorcu ceketi", ""), ("bomber", "Nylon bomber", "Naylon bomber ceket", ""),
                  ("coat", "Long straight coat", "Uzun düz kaban", "cold")],
        "shoes": [("sneakers", "Slim leather sneakers", "İnce deri sneaker", ""), ("chelsea", "Worn-in Chelsea boots", "Yıpratılmış Chelsea bot", "cold"),
                  ("knee_boots", "Flat knee boots", "Düz diz altı çizme", "f")],
        "accessory": [("sunglasses", "Narrow sunglasses", "Dar çerçeve gözlük", ""), ("shoulder_bag", "Leather shoulder bag", "Deri omuz çantası", "f"),
                      ("belt", "Studded belt", "Zımbalı kemer", ""), ("ring", "Silver signet ring", "Gümüş yüzük", "")],
    },
    "vintage": {
        "top": [("camp_shirt", "Camp-collar shirt", "Apaş yaka gömlek", ""), ("polo", "Textured knit polo", "Dokulu örgü polo", ""),
                ("henley", "Waffle henley", "Waffle düğmeli yaka", ""), ("sweater_vest", "Wool sweater vest", "Yün süveter", "cold"),
                ("jersey", "Retro football jersey", "Retro futbol forması", "")],
        "bottom": [("jeans", "Faded straight jeans", "Solmuş düz jean", ""), ("pleated_trousers", "High-waist pleated trousers", "Yüksek bel pileli pantolon", ""),
                   ("flared_jeans", "Flared jeans", "İspanyol paça jean", ""), ("shorts", "Pleated twill shorts", "Pileli gabardin şort", "hot")],
        "one_piece": [("shirt_dress", "Belted shirt dress", "Kemerli gömlek elbise", "f")],
        "outer": [("denim_jacket", "Worn denim jacket", "Eskitilmiş kot ceket", ""), ("work_jacket", "Canvas chore jacket", "Kanvas işçi ceketi", ""),
                  ("leather_jacket", "Leather blouson", "Bel boyu deri ceket", ""), ("peacoat", "Wool peacoat", "Denizci kabanı", "cold")],
        "shoes": [("loafers", "Penny loafers", "Penny loafer", ""), ("runners", "Retro suede runners", "Retro süet koşu ayakkabısı", ""),
                  ("work_boots", "Leather work boots", "Deri postal", "cold")],
        "accessory": [("belt", "Worn leather belt", "Eskitilmiş deri kemer", ""), ("eyeglasses", "Round eyeglasses", "Yuvarlak gözlük", ""),
                      ("messenger_bag", "Leather satchel", "Deri postacı çantası", ""), ("watch", "Vintage watch", "Eski tarz saat", "")],
    },
    "starboy": {
        "top": [("tank", "Ribbed tank", "Fitilli atlet", "hot"), ("tshirt", "Fitted heavyweight tee", "Oturan kalın tişört", ""),
                ("oversize_tee", "Boxy tee", "Kutu kesim tişört", ""), ("zip_hoodie", "Cropped zip hoodie", "Kısa fermuarlı kapüşonlu", ""),
                ("jersey", "Mesh jersey", "File forma", "")],
        "bottom": [("baggy_jeans", "Stacked baggy jeans", "Paçası yığılan baggy jean", ""), ("cargo", "Loose cargo trousers", "Bol kargo pantolon", ""),
                   ("long_denim_shorts", "Long denim shorts", "Uzun kot şort", "hot")],
        "one_piece": [],
        "outer": [("leather_jacket", "Cropped leather jacket", "Kısa deri ceket", ""), ("varsity", "Wool varsity jacket", "Yün kolej ceketi", ""),
                  ("puffer", "Glossy puffer", "Parlak şişme mont", "cold")],
        "shoes": [("chunky_sneakers", "Chunky sneakers", "Kalın tabanlı sneaker", ""), ("high_tops", "Leather high-tops", "Deri bilekli sneaker", ""),
                  ("work_boots", "Lace-up boots", "Bağcıklı bot", "cold")],
        "accessory": [("sunglasses", "Wraparound sunglasses", "Yüzü saran gözlük", ""), ("ring", "Bold silver ring", "İri gümüş yüzük", ""),
                      ("bracelet", "Chain bracelet", "Zincir bileklik", ""), ("beanie", "Short beanie", "Kısa bere", "cold")],
    },
    "techwear": {
        "top": [("longsleeve", "Technical long sleeve", "Teknik kumaş uzun kollu", ""), ("zip_hoodie", "Bonded zip hoodie", "Teknik fermuarlı kapüşonlu", ""),
                ("tshirt", "Quick-dry tee", "Çabuk kuruyan tişört", ""), ("turtleneck", "Thermal high-neck top", "Termal dik yaka üst", "cold")],
        "bottom": [("cargo", "Tapered cargo trousers", "Dar paça kargo pantolon", ""), ("joggers", "Water-resistant joggers", "Su itici jogger", ""),
                   ("shorts", "Technical shorts", "Teknik şort", "hot")],
        "one_piece": [],
        "outer": [("raincoat", "Waterproof shell", "Su geçirmez yağmurluk", ""), ("gilet", "Packable gilet", "Katlanabilir şişme yelek", ""),
                  ("parka", "Hooded technical parka", "Kapüşonlu teknik parka", "cold")],
        "shoes": [("runners", "Trail runners", "Arazi koşu ayakkabısı", ""), ("work_boots", "Technical lace-up boots", "Teknik bağcıklı bot", "cold"),
                  ("high_tops", "Sock high-tops", "Çorap tipi bilekli sneaker", "")],
        "accessory": [("messenger_bag", "Strapped messenger bag", "Kayışlı postacı çantası", ""), ("backpack", "Roll-top backpack", "Katlamalı sırt çantası", ""),
                      ("cap", "Technical cap", "Teknik şapka", ""), ("gloves", "Technical gloves", "Teknik eldiven", "cold")],
    },
    "y2k": {
        "top": [("jersey", "Oversized jersey", "Oversize forma", ""), ("zip_hoodie", "Cropped zip hoodie", "Kısa fermuarlı kapüşonlu", ""),
                ("oversize_tee", "Printed oversized tee", "Baskılı oversize tişört", ""), ("crop_tee", "Baby tee", "Dar kısa tişört", "f")],
        "bottom": [("baggy_jeans", "Wide baggy jeans", "Çok bol jean", ""), ("long_denim_shorts", "Knee-length denim shorts", "Diz boyu kot şort", "hot"),
                   ("wide_joggers", "Wide track pants", "Bol eşofman altı", ""), ("mini_skirt", "Low-rise mini skirt", "Düşük bel mini etek", "f")],
        "one_piece": [("mini_dress", "Fitted mini dress", "Vücuda oturan mini elbise", "f")],
        "outer": [("track_jacket", "Retro track jacket", "Retro eşofman üstü", ""), ("varsity", "Varsity jacket", "Kolej ceketi", ""),
                  ("puffer", "Short glossy puffer", "Kısa parlak şişme mont", "cold")],
        "shoes": [("chunky_sneakers", "Skate sneakers", "Kaykaycı sneaker", ""), ("runners", "Metallic runners", "Metalik koşu ayakkabısı", ""),
                  ("platforms", "Platform shoes", "Platform ayakkabı", "f")],
        "accessory": [("cap", "Curved cap", "Kıvrık siperli şapka", ""), ("bracelet", "Chain bracelet", "Zincir bileklik", ""),
                      ("shoulder_bag", "Mini shoulder bag", "Mini omuz çantası", "f"), ("sunglasses", "Tinted sunglasses", "Renkli camlı gözlük", "")],
    },
    "elegant": {
        "top": [("shirt", "Fine poplin shirt", "İnce poplin gömlek", ""), ("turtleneck", "Merino turtleneck", "Merinos balıkçı yaka", "cold"),
                ("waistcoat", "Tailored waistcoat", "Kesimli yelek", ""), ("polo", "Fine-knit polo", "İnce örgü polo", ""),
                ("blouse", "Silk blouse", "İpek bluz", "f")],
        "bottom": [("pleated_trousers", "Pleated wool trousers", "Pileli yün pantolon", ""), ("trousers", "Pressed trousers", "Ütülü kumaş pantolon", ""),
                   ("linen_pants", "Linen tailored trousers", "Keten kumaş pantolon", "hot"), ("pencil_skirt", "Wool pencil skirt", "Yün kalem etek", "f")],
        "one_piece": [("dress", "Draped midi dress", "Drapeli midi elbise", "f")],
        "outer": [("db_blazer", "Double-breasted blazer", "Kruvaze blazer", ""), ("coat", "Long wool overcoat", "Uzun yün palto", "cold"),
                  ("trench", "Classic trench", "Klasik trençkot", "")],
        "shoes": [("oxfords", "Polished oxfords", "Cilalı Oxford", ""), ("loafers", "Fine leather loafers", "İnce deri loafer", ""),
                  ("chelsea", "Polished Chelsea boots", "Cilalı Chelsea bot", "cold"), ("heels", "Pointed pumps", "Sivri burun topuklu", "f")],
        "accessory": [("tie", "Silk tie", "İpek kravat", ""), ("watch", "Dress watch", "Klasik saat", ""), ("belt", "Slim leather belt", "İnce deri kemer", ""),
                      ("clutch", "Satin clutch", "Saten el çantası", "f")],
    },
    "coastal": {
        "top": [("linen_shirt", "Loose linen shirt", "Bol keten gömlek", ""), ("cable_knit", "Cotton cable knit", "Pamuklu saç örgülü kazak", "cold"),
                ("camisole", "Linen camisole", "Keten askılı üst", "f"), ("tshirt", "Striped cotton tee", "Çizgili pamuklu tişört", "")],
        "bottom": [("linen_pants", "Wide linen trousers", "Bol paça keten pantolon", ""), ("tailored_shorts", "Linen shorts", "Keten şort", "hot"),
                   ("maxi_skirt", "Cotton maxi skirt", "Pamuklu uzun etek", "f"), ("jeans", "Relaxed straight jeans", "Rahat düz jean", "")],
        "one_piece": [("maxi_dress", "Airy cotton maxi dress", "Havadar pamuklu uzun elbise", "f"), ("shirt_dress", "Linen shirt dress", "Keten gömlek elbise", "f")],
        "outer": [("cardigan", "Chunky cotton cardigan", "Kalın pamuklu hırka", ""), ("trench", "Light trench", "İnce trençkot", ""),
                  ("coat", "Soft wool coat", "Yumuşak yün kaban", "cold")],
        "shoes": [("espadrilles", "Canvas espadrilles", "Kanvas espadril", "hot"), ("sandals", "Leather sandals", "Deri sandalet", "hot"),
                  ("sneakers", "Canvas sneakers", "Kanvas sneaker", ""), ("loafers", "Soft suede loafers", "Yumuşak süet loafer", "")],
        "accessory": [("tote", "Woven tote", "Örgü büyük çanta", ""), ("bucket_hat", "Linen bucket hat", "Keten balıkçı şapkası", ""),
                      ("silk_scarf", "Printed silk scarf", "Desenli fular", "f"), ("bracelet", "Fine bracelet", "İnce bileklik", "")],
    },
    "tomboy_chic": {
        "top": [("shirt", "Oversized poplin shirt", "Oversize poplin gömlek", ""), ("waistcoat", "Tailored waistcoat", "Kesimli yelek", ""),
                ("oversize_tee", "Boxy cotton tee", "Kutu kesim pamuklu tişört", ""), ("vneck_knit", "Loose V-neck knit", "Bol V yaka triko", "cold")],
        "bottom": [("wide_trousers", "Pleated wide trousers", "Pileli bol pantolon", ""), ("baggy_jeans", "Loose jeans", "Bol jean", ""),
                   ("chinos", "Straight chinos", "Düz chino pantolon", ""), ("tailored_shorts", "Long tailored shorts", "Uzun kumaş şort", "hot")],
        "one_piece": [("jumpsuit", "Tailored jumpsuit", "Kumaş tulum", "f")],
        "outer": [("db_blazer", "Oversized blazer", "Oversize blazer", ""), ("bomber", "Wool bomber", "Yün bomber ceket", ""),
                  ("coat", "Long menswear coat", "Uzun maskülen kaban", "cold")],
        "shoes": [("loafers", "Chunky loafers", "Kalın tabanlı loafer", ""), ("oxfords", "Leather oxfords", "Deri Oxford", ""),
                  ("sneakers", "Slim leather sneakers", "İnce deri sneaker", ""), ("chelsea", "Chelsea boots", "Chelsea bot", "cold")],
        "accessory": [("tie", "Loose silk tie", "Gevşek ipek kravat", ""), ("cap", "Washed cap", "Yıkanmış şapka", ""),
                      ("belt", "Leather belt", "Deri kemer", ""), ("tote", "Large leather tote", "Büyük deri çanta", "")],
    },
    "boho_chic": {
        "top": [("ruffle_blouse", "Ruffled cotton blouse", "Fırfırlı pamuklu bluz", "f"), ("off_shoulder", "Off-shoulder top", "Omuzları açık üst", "f"),
                ("linen_shirt", "Embroidered linen shirt", "İşlemeli keten gömlek", ""), ("knit", "Open-knit sweater", "Seyrek örgü kazak", "cold")],
        "bottom": [("flared_jeans", "Flared jeans", "İspanyol paça jean", ""), ("ruffle_skirt", "Tiered ruffle skirt", "Katlı fırfırlı etek", "f"),
                   ("maxi_skirt", "Flowing maxi skirt", "Dökümlü uzun etek", "f"), ("linen_pants", "Loose linen trousers", "Bol keten pantolon", "")],
        "one_piece": [("ruffle_dress", "Tiered ruffle dress", "Katlı fırfırlı elbise", "f"), ("maxi_dress", "Printed maxi dress", "Desenli uzun elbise", "f")],
        "outer": [("suede_fringe", "Fringed suede jacket", "Püsküllü süet ceket", ""), ("denim_jacket", "Washed denim jacket", "Yıkanmış kot ceket", ""),
                  ("coat", "Long wool wrap coat", "Kuşaklı uzun yün kaban", "cold")],
        "shoes": [("slouch_boots", "Slouchy suede boots", "Körüklü süet çizme", "f"), ("sandals", "Leather sandals", "Deri sandalet", "hot"),
                  ("espadrilles", "Lace-up espadrilles", "Bağcıklı espadril", "hot"), ("boots", "Suede ankle boots", "Süet bot", "")],
        "accessory": [("wide_belt", "Wide leather belt", "Kalın deri kemer", "f"), ("necklace", "Layered necklace", "Katlı kolye", "f"),
                      ("crossbody", "Suede crossbody", "Süet çapraz çanta", ""), ("earrings", "Drop earrings", "Sallantılı küpe", "f")],
    },
    "chic": {
        "top": [("knit", "Fine cashmere knit", "İnce kaşmir triko", "cold"), ("tshirt", "Fitted striped tee", "Oturan çizgili tişört", ""),
                ("blouse", "Silk blouse", "İpek bluz", "f"), ("peplum_top", "Peplum top", "Peplum bluz", "f"), ("shirt", "Crisp poplin shirt", "Poplin gömlek", "")],
        "bottom": [("jeans", "Straight unwashed jeans", "Ham denim düz jean", ""), ("pencil_skirt", "Wool pencil skirt", "Yün kalem etek", "f"),
                   ("trousers", "Cigarette trousers", "Bilek boy dar pantolon", ""), ("mini_skirt", "Tweed mini skirt", "Tüvit mini etek", "f")],
        "one_piece": [("dress", "Fitted midi dress", "Oturan midi elbise", "f"), ("mini_dress", "A-line mini dress", "A kesim mini elbise", "f")],
        "outer": [("tweed_jacket", "Cropped tweed jacket", "Kısa tüvit ceket", "f"), ("trench", "Belted trench", "Kemerli trençkot", ""),
                  ("blazer", "Fitted blazer", "Oturan blazer", ""), ("coat", "Tailored wool coat", "Kesimli yün kaban", "cold")],
        "shoes": [("ballet_flats", "Cap-toe ballet flats", "Burnu kontrast babet", "f"), ("kitten_heels", "Slingback kitten heels", "Arkası bantlı alçak topuklu", "f"),
                  ("knee_boots", "Leather knee boots", "Deri diz altı çizme", "cold f"), ("loafers", "Slim loafers", "İnce loafer", "")],
        "accessory": [("silk_scarf", "Silk scarf", "İpek fular", ""), ("shoulder_bag", "Quilted shoulder bag", "Kapitone omuz çantası", "f"),
                      ("earrings", "Pearl earrings", "İnci küpe", "f"), ("sunglasses", "Cat-eye sunglasses", "Kedi gözü gözlük", "")],
    },
    "mob_wife": {
        "top": [("bodysuit", "Fitted bodysuit", "Vücuda oturan bodysuit", "f"), ("turtleneck", "Fitted turtleneck", "Oturan balıkçı yaka", "cold"),
                ("lace_cami", "Lace camisole", "Dantelli askılı üst", "f"), ("blouse", "Satin blouse", "Saten bluz", "f")],
        "bottom": [("pencil_skirt", "Leather pencil skirt", "Deri kalem etek", "f"), ("slim_jeans", "Slim high-rise jeans", "Yüksek bel dar jean", ""),
                   ("trousers", "Leather trousers", "Deri pantolon", ""), ("mini_skirt", "Leather mini skirt", "Deri mini etek", "f")],
        "one_piece": [("mini_dress", "Fitted mini dress", "Vücuda oturan mini elbise", "f"), ("dress", "Draped jersey dress", "Drapeli jarse elbise", "f")],
        "outer": [("fur_coat", "Long faux-fur coat", "Uzun suni kürk", "cold f"), ("leather_jacket", "Belted leather jacket", "Kemerli deri ceket", ""),
                  ("blazer", "Sharp-shoulder blazer", "Dik omuzlu blazer", "")],
        "shoes": [("knee_boots", "Heeled knee boots", "Topuklu diz altı çizme", "f"), ("heels", "Pointed stilettos", "Sivri burun stiletto", "f"),
                  ("boots", "Heeled ankle boots", "Topuklu bot", "")],
        "accessory": [("sunglasses", "Oversized sunglasses", "İri çerçeveli gözlük", ""), ("earrings", "Bold hoops", "İri halka küpe", "f"),
                      ("shoulder_bag", "Chain shoulder bag", "Zincir askılı çanta", "f"), ("tights", "Sheer tights", "İnce külotlu çorap", "f")],
    },
    "frugal_chic": {
        "top": [("shirt", "Classic poplin shirt", "Klasik poplin gömlek", ""), ("tshirt", "Good cotton tee", "Kaliteli pamuklu tişört", ""),
                ("vneck_knit", "Wool V-neck knit", "Yün V yaka triko", "cold"), ("longsleeve", "Fine long sleeve", "İnce uzun kollu", "")],
        "bottom": [("jeans", "Straight mid-rise jeans", "Orta bel düz jean", ""), ("trousers", "Straight wool trousers", "Düz yün pantolon", ""),
                   ("chinos", "Cotton chinos", "Pamuklu chino", ""), ("skirt", "A-line midi skirt", "A kesim midi etek", "f")],
        "one_piece": [("shirt_dress", "Cotton shirt dress", "Pamuklu gömlek elbise", "f")],
        "outer": [("trench", "Timeless trench", "Zamansız trençkot", ""), ("blazer", "Second-hand wool blazer", "İkinci el yün blazer", ""),
                  ("coat", "Straight wool coat", "Düz yün kaban", "cold"), ("cardigan", "Fine wool cardigan", "İnce yün hırka", "")],
        "shoes": [("ballet_flats", "Plain ballet flats", "Sade babet", "f"), ("sneakers", "Canvas sneakers", "Kanvas sneaker", ""),
                  ("loafers", "Leather loafers", "Deri loafer", ""), ("boots", "Plain ankle boots", "Sade bot", "cold")],
        "accessory": [("tote", "Plain canvas tote", "Düz kanvas çanta", ""), ("silk_scarf", "Small silk scarf", "Küçük fular", ""),
                      ("belt", "Leather belt", "Deri kemer", ""), ("watch", "Simple watch", "Sade saat", "")],
    },
    "romantic": {
        "top": [("ruffle_blouse", "Ruffle-collar blouse", "Fırfır yakalı bluz", "f"), ("lace_cami", "Lace camisole", "Dantelli askılı üst", "f"),
                ("knit", "Soft pointelle knit", "Ajurlu yumuşak triko", "cold"), ("peplum_top", "Peplum top", "Peplum bluz", "f"), ("shirt", "Soft voile shirt", "Yumuşak vual gömlek", "")],
        "bottom": [("pleated_skirt", "Flowing pleated skirt", "Dökümlü pileli etek", "f"), ("ruffle_skirt", "Ruffled midi skirt", "Fırfırlı midi etek", "f"),
                   ("jeans", "Straight vintage-wash jeans", "Yumuşak düz jean", ""), ("trousers", "Soft draped trousers", "Dökümlü pantolon", "")],
        "one_piece": [("slip_dress", "Lace-trim slip dress", "Dantel kenarlı askılı elbise", "f"), ("ruffle_dress", "Ruffled tea dress", "Fırfırlı midi elbise", "f")],
        "outer": [("cardigan", "Fitted pearl-button cardigan", "İnci düğmeli hırka", ""), ("coat", "Waisted wool coat", "Bele oturan yün kaban", "cold"),
                  ("trench", "Soft trench", "Yumuşak trençkot", "")],
        "shoes": [("ballet_flats", "Ribbon ballet flats", "Kurdeleli babet", "f"), ("kitten_heels", "Satin kitten heels", "Saten alçak topuklu", "f"),
                  ("boots", "Lace-up ankle boots", "Bağcıklı bot", "cold"), ("loafers", "Soft leather loafers", "Yumuşak deri loafer", "")],
        "accessory": [("headband", "Velvet headband", "Kadife saç bandı", "f"), ("necklace", "Fine pearl necklace", "İnce inci kolye", "f"),
                      ("clutch", "Small satin clutch", "Küçük saten el çantası", "f"), ("bracelet", "Fine bracelet", "İnce bileklik", "")],
    },
    "dark_academia": {
        "top": [("turtleneck", "Wool turtleneck", "Yün balıkçı yaka", "cold"), ("sweater_vest", "Argyle sweater vest", "Baklava desenli süveter", ""),
                ("shirt", "Oxford shirt", "Oxford gömlek", ""), ("cable_knit", "Heavy cable knit", "Kalın saç örgülü kazak", "cold")],
        "bottom": [("pleated_skirt", "Pleated wool skirt", "Pileli yün etek", "f"), ("pleated_trousers", "Pleated wool trousers", "Pileli yün pantolon", ""),
                   ("trousers", "Tweed trousers", "Tüvit pantolon", "")],
        "one_piece": [("knit_dress", "Fine-knit collar dress", "Yakalı triko elbise", "f")],
        "outer": [("tweed_jacket", "Tweed blazer", "Tüvit blazer", "f"), ("blazer", "Wool blazer", "Yün blazer", ""), ("trench", "Long trench", "Uzun trençkot", ""),
                  ("coat", "Long wool coat", "Uzun yün palto", "cold")],
        "shoes": [("oxfords", "Brogue oxfords", "Delikli Oxford", ""), ("loafers", "Leather penny loafers", "Deri penny loafer", ""),
                  ("chelsea", "Leather Chelsea boots", "Deri Chelsea bot", "cold")],
        "accessory": [("beret", "Wool beret", "Yün Fransız beresi", "f"), ("messenger_bag", "Leather satchel", "Deri postacı çantası", ""),
                      ("eyeglasses", "Round eyeglasses", "Yuvarlak gözlük", ""), ("tights", "Opaque tights", "Kalın külotlu çorap", "f")],
    },
}

# The six oldest styles, widened with the newer types: what people wear in them (see style_looks.py).
WIDER_PIECES: dict[str, dict[str, list[P]]] = {
    "sporty": {
        "top": [("half_zip", "Half-zip training top", "Yarım fermuarlı antrenman üstü", ""),
                ("sweatshirt", "Loopback sweatshirt", "Pamuklu sweatshirt", ""),
                ("zip_hoodie", "Zip-up training hoodie", "Fermuarlı antrenman kapüşonlusu", ""),
                ("longsleeve", "Fitted training long sleeve", "Vücuda oturan uzun kollu antrenman üstü", ""),
                ("oversize_tee", "Oversized gym tee", "Oversize antrenman tişörtü", ""),
                ("crop_tee", "Cropped training tee", "Kısa antrenman tişörtü", "f hot")],
        "bottom": [("wide_joggers", "Wide-leg joggers", "Bol paça eşofman altı", ""),
                   ("leggings", "High-waist training leggings", "Yüksek bel antrenman taytı", "f")],
        "outer": [("track_jacket", "Track jacket", "Eşofman üstü ceket", ""), ("gilet", "Quilted running vest", "Kapitone koşu yeleği", "cold"),
                  ("parka", "Hooded parka", "Kapüşonlu parka", "cold"), ("long_puffer", "Long puffer coat", "Uzun şişme mont", "cold")],
        "shoes": [("runners", "Running shoes", "Koşu ayakkabısı", ""), ("chunky_sneakers", "Chunky trainers", "Kalın tabanlı spor ayakkabı", ""),
                  ("high_tops", "High-top trainers", "Bilekli spor ayakkabı", "")],
        "accessory": [("backpack", "Light backpack", "Hafif sırt çantası", ""), ("crossbody", "Small crossbody", "Küçük çapraz çanta", ""),
                      ("sunglasses", "Sport sunglasses", "Spor güneş gözlüğü", ""), ("headband", "Sport headband", "Spor saç bandı", "f"),
                      ("beanie", "Running beanie", "Koşu beresi", "cold"), ("shoulder_bag", "Nylon shoulder bag", "Naylon omuz çantası", "f")],
    },
    "old_money": {
        "top": [("cable_knit", "Cable-knit jumper", "Saç örgülü kazak", "cold"), ("vneck_knit", "Fine V-neck knit", "İnce V yaka triko", ""),
                ("sweater_vest", "Cable sweater vest", "Saç örgülü süveter", ""), ("half_zip", "Fine half-zip knit", "İnce yarım fermuarlı triko", ""),
                ("turtleneck", "Cashmere turtleneck", "Kaşmir balıkçı yaka", "cold"),
                ("linen_shirt", "Washed linen shirt", "Yıkanmış keten gömlek", ""), ("waistcoat", "Tailored waistcoat", "Kesimli yelek", ""),
                ("off_shoulder", "Off-shoulder knit", "Omuzları açık triko", "f")],
        "bottom": [("pleated_trousers", "High-waist pleated trousers", "Yüksek bel pileli pantolon", ""),
                   ("wide_trousers", "Wide wool trousers", "Bol paça yün pantolon", ""), ("chinos", "Pressed chinos", "Ütülü chino", ""),
                   ("linen_pants", "Straight linen trousers", "Düz kesim keten pantolon", "hot"),
                   ("tailored_shorts", "Pleated tailored shorts", "Pileli kumaş şort", "hot"),
                   ("pleated_skirt", "Pleated midi skirt", "Pileli midi etek", "f"), ("maxi_skirt", "Flowing maxi skirt", "Dökümlü uzun etek", "f"),
                   ("mini_skirt", "Wool mini skirt", "Yün mini etek", "f"), ("flared_jeans", "Flared dark jeans", "İspanyol paça koyu jean", "f")],
        "one_piece": [("knit_dress", "Fine knit midi dress", "İnce triko midi elbise", "f")],
        "outer": [("trench", "Belted trench", "Kemerli trençkot", ""), ("db_blazer", "Double-breasted blazer", "Kruvaze blazer", ""),
                  ("peacoat", "Wool peacoat", "Yün denizci kabanı", "cold")],
        "shoes": [("oxfords", "Polished oxfords", "Cilalı oxford ayakkabı", ""), ("chelsea", "Suede Chelsea boots", "Süet Chelsea bot", "cold"),
                  ("boots", "Leather ankle boots", "Deri bot", "cold"), ("ballet_flats", "Leather ballet flats", "Deri babet", "f"),
                  ("kitten_heels", "Slingback kitten heels", "Arkası açık alçak topuklu", "f"),
                  ("knee_boots", "Riding boots", "Binici çizmesi", "f cold"), ("sandals", "Leather sandals", "Deri sandalet", "hot")],
        "accessory": [("bag", "Top-handle leather bag", "Saplı deri çanta", ""), ("scarf", "Cashmere scarf", "Kaşmir atkı", "cold"),
                      ("tie", "Silk tie", "İpek kravat", ""), ("tote", "Woven tote", "Hasır dokulu çanta", ""),
                      ("tights", "Fine tights", "İnce külotlu çorap", "f cold"), ("silk_scarf", "Silk scarf", "İpek fular", "f")],
    },
    "classic": {
        "top": [("turtleneck", "Fine merino turtleneck", "İnce merinos balıkçı yaka", "cold"),
                ("vneck_knit", "Fine V-neck knit", "İnce V yaka triko", ""), ("waistcoat", "Tailored waistcoat", "Kesimli yelek", ""),
                ("polo", "Fine knit polo", "İnce triko polo", ""), ("linen_shirt", "Linen shirt", "Keten gömlek", "hot"),
                ("camisole", "Silk camisole", "İpek askılı üst", "f")],
        "bottom": [("pleated_trousers", "Pleated wool trousers", "Pileli yün pantolon", ""),
                   ("wide_trousers", "Wide tailored trousers", "Bol paça kumaş pantolon", ""),
                   ("linen_pants", "Tailored linen trousers", "Kesimli keten pantolon", "hot"), ("pencil_skirt", "Pencil skirt", "Kalem etek", "f")],
        "outer": [("db_blazer", "Double-breasted blazer", "Kruvaze blazer", ""), ("trench", "Belted trench coat", "Kemerli trençkot", ""),
                  ("peacoat", "Wool peacoat", "Yün denizci kabanı", "cold"), ("tweed_jacket", "Collarless tweed jacket", "Yakasız tüvit ceket", "f"),
                  ("coat", "Long wool coat", "Uzun yün kaban", "cold")],
        "shoes": [("oxfords", "Leather oxfords", "Deri oxford ayakkabı", ""), ("chelsea", "Slim Chelsea boots", "İnce Chelsea bot", ""),
                  ("kitten_heels", "Pointed kitten heels", "Sivri burunlu alçak topuklu", "f"),
                  ("knee_boots", "Leather knee boots", "Diz boyu deri çizme", "f cold"), ("sandals", "Leather sandals", "Deri sandalet", "f hot")],
        "accessory": [("tie", "Silk tie", "İpek kravat", ""), ("scarf", "Fine wool scarf", "İnce yün atkı", "cold"),
                      ("gloves", "Leather gloves", "Deri eldiven", "cold"), ("eyeglasses", "Slim frame glasses", "İnce çerçeveli gözlük", ""),
                      ("clutch", "Leather clutch", "Deri el çantası", "f"), ("earrings", "Small earrings", "Küçük küpe", "f"),
                      ("silk_scarf", "Silk scarf", "İpek fular", "f")],
    },
    "minimal": {
        "top": [("half_zip", "Fine half-zip knit", "İnce yarım fermuarlı triko", ""), ("henley", "Ribbed henley", "Fitilli düğmeli yaka üst", ""),
                ("polo", "Fine knit polo", "İnce triko polo", ""), ("linen_shirt", "Relaxed linen shirt", "Rahat keten gömlek", ""),
                ("sweatshirt", "Plain sweatshirt", "Düz sweatshirt", ""), ("turtleneck", "Slim turtleneck", "Dar balıkçı yaka", "cold"),
                ("sweater_vest", "Fine sweater vest", "İnce süveter", ""), ("tank", "Ribbed tank", "Fitilli atlet", "hot"),
                ("bodysuit", "Smooth bodysuit", "Pürüzsüz bodysuit", "f")],
        "bottom": [("wide_trousers", "Fluid wide trousers", "Dökümlü bol pantolon", ""),
                   ("pleated_trousers", "Clean pleated trousers", "Sade pileli pantolon", ""),
                   ("linen_pants", "Straight linen trousers", "Düz kesim keten pantolon", "hot"),
                   ("maxi_skirt", "Straight maxi skirt", "Düz kesim uzun etek", "f")],
        "one_piece": [("slip_dress", "Satin slip dress", "Saten askılı elbise", "f")],
        "outer": [("blazer", "Unstructured blazer", "Yumuşak kesim blazer", ""), ("cardigan", "Fine cardigan", "İnce hırka", ""),
                  ("leather_jacket", "Clean leather jacket", "Sade deri ceket", ""), ("trench", "Clean trench", "Sade trençkot", ""),
                  ("long_puffer", "Matte long puffer", "Mat uzun şişme mont", "cold")],
        "shoes": [("loafers", "Plain leather loafers", "Düz deri loafer", ""), ("oxfords", "Plain oxfords", "Düz oxford ayakkabı", ""),
                  ("chelsea", "Slim Chelsea boots", "İnce Chelsea bot", "cold"), ("ballet_flats", "Soft ballet flats", "Yumuşak babet", "f"),
                  ("sandals", "Slim strap sandals", "İnce bantlı sandalet", "hot"), ("mules", "Leather mules", "Deri mule", "f")],
        "accessory": [("belt", "Slim leather belt", "İnce deri kemer", ""), ("tote", "Soft leather tote", "Yumuşak deri büyük çanta", ""),
                      ("shoulder_bag", "Slim shoulder bag", "İnce omuz çantası", "f"), ("sunglasses", "Slim sunglasses", "İnce güneş gözlüğü", ""),
                      ("eyeglasses", "Thin metal glasses", "İnce metal gözlük", ""), ("scarf", "Plain wool scarf", "Düz yün atkı", "cold")],
    },
    "streetwear": {
        "top": [("oversize_tee", "Boxy heavy tee", "Kalın kumaş bol tişört", ""), ("zip_hoodie", "Boxy zip hoodie", "Bol fermuarlı kapüşonlu", ""),
                ("sweatshirt", "Washed sweatshirt", "Yıkanmış sweatshirt", ""), ("jersey", "Mesh jersey", "File forma", ""),
                ("half_zip", "Boxy half-zip", "Bol yarım fermuarlı üst", ""), ("camp_shirt", "Boxy camp shirt", "Bol kısa kollu gömlek", ""),
                ("shirt", "Oversized shirt", "Oversize gömlek", ""), ("tank", "Ribbed tank", "Fitilli atlet", "hot"),
                ("turtleneck", "Slim turtleneck", "Dar balıkçı yaka", "cold"), ("crop_tee", "Cropped tee", "Kısa tişört", "f"),
                ("lace_cami", "Lace-trim camisole", "Dantel kenarlı askılı üst", "f hot")],
        "bottom": [("baggy_jeans", "Washed baggy jeans", "Yıkanmış baggy jean", ""), ("cargo", "Wide cargo trousers", "Bol kargo pantolon", ""),
                   ("wide_joggers", "Wide joggers", "Bol eşofman altı", ""), ("long_denim_shorts", "Long denim shorts", "Uzun kot şort", "hot"),
                   ("denim_skirt", "Denim midi skirt", "Kot midi etek", "f")],
        "outer": [("leather_jacket", "Boxy leather jacket", "Kutu kesim deri ceket", ""),
                  ("denim_jacket", "Washed denim jacket", "Yıkanmış kot ceket", ""), ("varsity", "Wool varsity jacket", "Yün kolej ceketi", ""),
                  ("track_jacket", "Track jacket", "Eşofman üstü ceket", ""), ("work_jacket", "Canvas work jacket", "Kanvas iş ceketi", ""),
                  ("bomber", "Nylon bomber", "Naylon bomber ceket", ""), ("parka", "Hooded parka", "Kapüşonlu parka", "cold")],
        "shoes": [("high_tops", "Leather high-tops", "Deri bilekli sneaker", ""), ("work_boots", "Lace-up work boots", "Bağcıklı iş botu", ""),
                  ("chunky_sneakers", "Thick-sole sneakers", "Kalın tabanlı spor ayakkabı", ""),
                  ("runners", "Retro runners", "Retro koşu ayakkabısı", ""), ("mules", "Pointed mules", "Sivri burunlu mule", "f")],
        "accessory": [("backpack", "Roomy backpack", "Geniş sırt çantası", ""), ("tote", "Canvas tote", "Kanvas çanta", ""),
                      ("belt", "Wide leather belt", "Kalın deri kemer", ""), ("shoulder_bag", "Small shoulder bag", "Küçük omuz çantası", "f"),
                      ("tie", "Loose tie", "Gevşek kravat", ""), ("ring", "Silver ring", "Gümüş yüzük", "")],
    },
    "casual": {
        "top": [("sweatshirt", "Soft crewneck sweatshirt", "Yumuşak sweatshirt", ""),
                ("half_zip", "Cotton half-zip", "Pamuklu yarım fermuarlı üst", ""), ("hoodie", "Soft hoodie", "Yumuşak kapüşonlu", ""),
                ("polo", "Cotton polo", "Pamuklu polo", ""), ("oversize_tee", "Oversized cotton tee", "Oversize pamuklu tişört", ""),
                ("linen_shirt", "Easy linen shirt", "Rahat keten gömlek", ""), ("denim_shirt", "Washed denim shirt", "Yıkanmış kot gömlek", ""),
                ("camp_shirt", "Camp-collar shirt", "Açık yaka kısa kollu gömlek", "hot"), ("tank", "Cotton tank", "Pamuklu atlet", "hot"),
                ("cable_knit", "Cable-knit jumper", "Saç örgülü kazak", "cold"), ("turtleneck", "Soft turtleneck", "Yumuşak balıkçı yaka", "cold"),
                ("camisole", "Cotton camisole", "Pamuklu askılı üst", "f hot")],
        "bottom": [("baggy_jeans", "Loose jeans", "Bol jean", ""), ("slim_jeans", "Slim jeans", "Dar kesim jean", ""),
                   ("chinos", "Cotton chinos", "Pamuklu chino", ""), ("cargo", "Relaxed cargo trousers", "Rahat kargo pantolon", ""),
                   ("wide_trousers", "Easy wide trousers", "Rahat bol pantolon", ""),
                   ("linen_pants", "Drawstring linen trousers", "Bağcıklı keten pantolon", "hot"),
                   ("tailored_shorts", "Pleated cotton shorts", "Pileli pamuklu şort", "hot"),
                   ("long_denim_shorts", "Long denim shorts", "Uzun kot şort", "hot"), ("leggings", "Soft leggings", "Yumuşak tayt", "f"),
                   ("denim_shorts", "Denim shorts", "Kot şort", "f hot"), ("denim_skirt", "Denim midi skirt", "Kot midi etek", "f"),
                   ("ruffle_skirt", "Ruffled skirt", "Fırfırlı etek", "f")],
        "one_piece": [("shirt_dress", "Cotton shirt dress", "Pamuklu gömlek elbise", "f"),
                      ("maxi_dress", "Easy maxi dress", "Rahat uzun elbise", "f hot")],
        "outer": [("denim_jacket", "Washed denim jacket", "Yıkanmış kot ceket", ""),
                  ("leather_jacket", "Soft leather jacket", "Yumuşak deri ceket", ""), ("work_jacket", "Cotton work jacket", "Pamuklu iş ceketi", ""),
                  ("gilet", "Padded vest", "Şişme yelek", "cold"), ("parka", "Hooded parka", "Kapüşonlu parka", "cold"),
                  ("peacoat", "Wool peacoat", "Yün denizci kabanı", "cold"), ("long_puffer", "Long puffer coat", "Uzun şişme mont", "cold")],
        "shoes": [("runners", "Everyday runners", "Günlük koşu ayakkabısı", ""), ("loafers", "Soft leather loafers", "Yumuşak deri loafer", ""),
                  ("chelsea", "Suede Chelsea boots", "Süet Chelsea bot", "cold"), ("espadrilles", "Canvas espadrilles", "Kanvas espadril", "hot"),
                  ("ballet_flats", "Soft ballet flats", "Yumuşak babet", "f")],
        "accessory": [("belt", "Leather belt", "Deri kemer", ""), ("tote", "Soft canvas tote", "Yumuşak kanvas çanta", ""),
                      ("shoulder_bag", "Small shoulder bag", "Küçük omuz çantası", "f"), ("beanie", "Ribbed beanie", "Fitilli bere", "cold"),
                      ("scarf", "Soft wool scarf", "Yumuşak yün atkı", "cold"), ("sunglasses", "Everyday sunglasses", "Günlük güneş gözlüğü", ""),
                      ("backpack", "Canvas backpack", "Kanvas sırt çantası", "")],
    },
}

# Pieces photographed after the Pinterest look: what those outfits showed and the app did not have yet.
LATER_PIECES: dict[str, dict[str, list[P]]] = {
    "sporty": {
        "top": [("zip_training_top", "Fitted zip training jacket", "Dar kesim fermuarlı antrenman üstü", "f")],
        "bottom": [("athletic_shorts", "Woven running shorts", "Dokuma koşu şortu", "hot"),
                   ("jersey_shorts", "Cotton sweat shorts", "Pamuklu eşofman şort", "")],
        "outer": [("windbreaker", "Crinkled nylon windbreaker", "Kırışık dokulu naylon rüzgârlık", "")],
        "shoes": [("court_sneakers", "Retro court sneakers", "Retro salon ayakkabısı", "")],
        "accessory": [("duffel", "Nylon gym duffel", "Naylon spor çantası", "")],
    },
    "old_money": {
        "top": [("knit_polo", "Contrast-collar knit polo", "Kontrast yakalı triko polo", ""),
                ("high_neck_tank", "Sleeveless high-neck knit", "Kolsuz dik yakalı triko", "f")],
        "outer": [("suede_jacket", "Short suede jacket", "Kısa süet ceket", "")],
        "shoes": [("heeled_boots", "Pointed ankle boots", "Sivri burunlu topuklu bot", "f cold")],
        "accessory": [("straw_bag", "Woven straw bag", "Örgü hasır çanta", "f hot")],
    },
    "classic": {
        "top": [("knit_polo", "Long-sleeve knit polo", "Uzun kollu triko polo", ""),
                ("high_neck_tank", "Sleeveless high-neck top", "Kolsuz dik yakalı üst", "f")],
        "outer": [("overshirt", "Wool overshirt", "Yün gömlek ceket", "")],
        "shoes": [("heeled_boots", "Pointed ankle boots", "Sivri burunlu topuklu bot", "f")],
    },
    "minimal": {
        "top": [("knit_polo", "Fine long-sleeve knit polo", "İnce uzun kollu triko polo", ""),
                ("high_neck_tank", "Ribbed high-neck tank", "Fitilli dik yakalı kolsuz üst", "f")],
        "outer": [("overshirt", "Clean wool overshirt", "Sade yün gömlek ceket", ""), ("suede_jacket", "Clean suede jacket", "Sade süet ceket", "")],
        "shoes": [("court_sneakers", "Slim retro sneakers", "İnce tabanlı retro sneaker", ""),
                  ("heeled_boots", "Sleek heeled boots", "Sade topuklu bot", "f"), ("clogs", "Plain suede clogs", "Düz süet sabo", "")],
    },
    "streetwear": {
        "bottom": [("jersey_shorts", "Heavy sweat shorts", "Kalın kumaş eşofman şort", ""), ("denim_mini", "Denim mini skirt", "Kot mini etek", "f")],
        "outer": [("windbreaker", "Boxy windbreaker", "Bol rüzgârlık", "")],
        "shoes": [("court_sneakers", "Low retro sneakers", "Alçak retro sneaker", ""),
                  ("clogs", "Chunky suede clogs", "Kalın tabanlı süet sabo", "")],
        "accessory": [("duffel", "Nylon duffel", "Naylon spor çantası", "")],
    },
    "casual": {
        "top": [("knit_polo", "Soft knit polo", "Yumuşak triko polo", "")],
        "bottom": [("jersey_shorts", "Soft sweat shorts", "Yumuşak eşofman şort", ""), ("denim_mini", "Denim mini skirt", "Kot mini etek", "f"),
                   ("ruffle_mini", "Ruffled mini skirt", "Fırfırlı mini etek", "f"),
                   ("wrap_skort", "Wrap-front skort", "Önü kapaklı şort etek", "f")],
        "outer": [("suede_jacket", "Soft suede jacket", "Yumuşak süet ceket", ""), ("overshirt", "Wool overshirt", "Yün gömlek ceket", ""),
                  ("windbreaker", "Light windbreaker", "Hafif rüzgârlık", "")],
        "shoes": [("court_sneakers", "Retro court sneakers", "Retro sneaker", ""), ("clogs", "Suede clogs", "Süet sabo", "")],
        "accessory": [("straw_bag", "Straw basket bag", "Hasır sepet çanta", "f hot")],
    },
    "vintage": {
        "top": [("knit_polo", "Contrast-collar knit polo", "Kontrast yakalı triko polo", "")],
        "outer": [("suede_jacket", "Worn-in suede jacket", "Yıpranmış süet ceket", "")],
        "shoes": [("court_sneakers", "Seventies court sneakers", "Yetmişler tarzı sneaker", "")],
    },
    "stockholm": {
        "shoes": [("court_sneakers", "Slim retro sneakers", "İnce retro sneaker", ""), ("clogs", "Suede clogs", "Süet sabo", "")],
    },
    "coastal": {
        "bottom": [("ruffle_mini", "Cotton ruffled mini", "Pamuklu fırfırlı mini etek", "f")],
        "accessory": [("straw_bag", "Straw basket bag", "Hasır sepet çanta", "f")],
    },
    "chic": {
        "top": [("high_neck_tank", "Fine high-neck shell", "İnce dik yakalı kolsuz üst", "f")],
        "shoes": [("heeled_boots", "Pointed heeled boots", "Sivri burunlu topuklu bot", "f")],
    },
    "romantic": {
        "bottom": [("ruffle_mini", "Tiered ruffled mini", "Kat kat fırfırlı mini etek", "f")],
    },
}

# What the outfits of the sixteen newer styles wear beyond their first lists (see style_looks.py): one shared name per type.
_COMMON: dict[str, tuple[str, str, str]] = {
    "slides": ("Rubber slides", "Kauçuk terlik", "hot"),
    "shorts": ("Loose shorts", "Rahat şort", "hot"),
    "bracelet": ("Slim bracelet", "İnce bileklik", ""),
    "crop_tee": ("Cropped tee", "Kısa tişört", "f"),
    "athletic_shorts": ("Woven sport shorts", "Dokuma spor şort", "hot"),
    "backpack": ("Roomy backpack", "Geniş sırt çantası", ""),
    "bag": ("Structured leather bag", "Formlu deri çanta", ""),
    "baggy_jeans": ("Loose washed jeans", "Yıkanmış bol jean", ""),
    "ballet_flats": ("Soft ballet flats", "Yumuşak babet", "f"),
    "beanie": ("Ribbed beanie", "Fitilli bere", "cold"),
    "belt": ("Slim leather belt", "İnce deri kemer", ""),
    "beret": ("Wool beret", "Yün Fransız beresi", "f"),
    "blazer": ("Relaxed blazer", "Rahat kesim blazer", ""),
    "blouse": ("Fluid blouse", "Dökümlü bluz", "f"),
    "boots": ("Leather ankle boots", "Deri bot", "cold"),
    "cable_knit": ("Cable-knit jumper", "Saç örgülü kazak", "cold"),
    "camisole": ("Fine-strap camisole", "İnce askılı üst", "f"),
    "camp_shirt": ("Camp-collar shirt", "Apaş yaka gömlek", ""),
    "cap": ("Washed cotton cap", "Yıkanmış pamuklu şapka", ""),
    "cardigan": ("Short fine cardigan", "Kısa ince hırka", ""),
    "cargo": ("Loose cargo trousers", "Bol kargo pantolon", ""),
    "chinos": ("Straight chinos", "Düz kesim chino", ""),
    "chunky_sneakers": ("Thick-sole sneakers", "Kalın tabanlı spor ayakkabı", ""),
    "clogs": ("Suede clogs", "Süet sabo", ""),
    "clutch": ("Leather clutch", "Deri el çantası", "f"),
    "coat": ("Long wool coat", "Uzun yün kaban", "cold"),
    "court_sneakers": ("Slim retro sneakers", "İnce retro sneaker", ""),
    "crossbody": ("Small crossbody", "Küçük çapraz çanta", ""),
    "denim_jacket": ("Washed denim jacket", "Yıkanmış kot ceket", ""),
    "denim_mini": ("Denim mini skirt", "Kot mini etek", "f"),
    "denim_shorts": ("Denim shorts", "Kot şort", "f hot"),
    "eyeglasses": ("Thin metal glasses", "İnce metal gözlük", ""),
    "flared_jeans": ("Low flared jeans", "Düşük bel İspanyol paça jean", ""),
    "gilet": ("Padded vest", "Şişme yelek", "cold"),
    "gloves": ("Leather gloves", "Deri eldiven", "cold"),
    "half_zip": ("Ribbed half-zip knit", "Fitilli yarım fermuarlı triko", ""),
    "heeled_boots": ("Pointed ankle boots", "Sivri burunlu topuklu bot", "f cold"),
    "heels": ("Pointed heels", "Sivri burunlu topuklu", "f"),
    "henley": ("Ribbed henley", "Fitilli düğmeli yaka üst", ""),
    "high_neck_tank": ("Fine high-neck shell", "İnce dik yakalı kolsuz üst", "f"),
    "high_tops": ("Canvas high-tops", "Kanvas bilekli sneaker", ""),
    "hoodie": ("Heavy cotton hoodie", "Kalın pamuklu kapüşonlu", ""),
    "jacket": ("Short clean jacket", "Kısa sade ceket", ""),
    "jeans": ("Straight washed jeans", "Yıkanmış düz jean", ""),
    "knee_boots": ("Leather knee boots", "Diz boyu deri çizme", "f cold"),
    "knit": ("Soft crewneck knit", "Yumuşak bisiklet yaka triko", "cold"),
    "knit_polo": ("Long-sleeve knit polo", "Uzun kollu triko polo", ""),
    "leather_jacket": ("Short leather jacket", "Kısa deri ceket", ""),
    "linen_pants": ("Straight linen trousers", "Düz kesim keten pantolon", "hot"),
    "linen_shirt": ("Washed linen shirt", "Yıkanmış keten gömlek", "hot"),
    "loafers": ("Leather loafers", "Deri loafer", ""),
    "long_denim_shorts": ("Long denim shorts", "Uzun kot şort", "hot"),
    "longsleeve": ("Fitted long-sleeve tee", "Vücuda oturan uzun kollu", ""),
    "maxi_skirt": ("Flowing maxi skirt", "Dökümlü uzun etek", "f"),
    "messenger_bag": ("Worn messenger bag", "Yıpranmış postacı çantası", ""),
    "mini_skirt": ("Wool mini skirt", "Yün mini etek", "f"),
    "mules": ("Pointed mules", "Sivri burunlu mule", "f"),
    "necklace": ("Layered necklace", "Katmanlı kolye", "f"),
    "off_shoulder": ("Off-shoulder knit", "Omuzları açık triko", "f"),
    "overshirt": ("Cotton overshirt", "Pamuklu gömlek ceket", ""),
    "oversize_tee": ("Oversized heavy tee", "Kalın kumaş bol tişört", ""),
    "oxfords": ("Polished oxfords", "Cilalı oxford ayakkabı", ""),
    "peacoat": ("Wool peacoat", "Yün denizci kabanı", "cold"),
    "pleated_skirt": ("Pleated midi skirt", "Pileli midi etek", "f"),
    "pleated_trousers": ("High-waist pleated trousers", "Yüksek bel pileli pantolon", ""),
    "polo": ("Fine knit polo", "İnce triko polo", ""),
    "puffer": ("Short puffer", "Kısa şişme mont", "cold"),
    "ring": ("Silver ring", "Gümüş yüzük", ""),
    "ruffle_blouse": ("Soft ruffled blouse", "Yumuşak fırfırlı bluz", "f"),
    "ruffle_mini": ("Ruffled mini skirt", "Fırfırlı mini etek", "f"),
    "runners": ("Retro runners", "Retro koşu ayakkabısı", ""),
    "sandals": ("Leather sandals", "Deri sandalet", "hot"),
    "scarf": ("Soft wool scarf", "Yumuşak yün atkı", "cold"),
    "shirt": ("Crisp cotton shirt", "Pamuklu gömlek", ""),
    "shoulder_bag": ("Soft shoulder bag", "Yumuşak omuz çantası", "f"),
    "silk_scarf": ("Silk scarf", "İpek fular", "f"),
    "slim_jeans": ("Slim jeans", "Dar kesim jean", ""),
    "slip_dress": ("Satin slip dress", "Saten askılı elbise", "f"),
    "slouch_boots": ("Suede slouch boots", "Süet körüklü çizme", "f cold"),
    "sneakers": ("Low leather sneakers", "Alçak deri sneaker", ""),
    "straw_bag": ("Straw basket bag", "Hasır sepet çanta", "f hot"),
    "suede_jacket": ("Short suede jacket", "Kısa süet ceket", ""),
    "sunglasses": ("Slim sunglasses", "İnce güneş gözlüğü", ""),
    "sweater_vest": ("Fine sweater vest", "İnce süveter", ""),
    "sweatshirt": ("Washed sweatshirt", "Yıkanmış sweatshirt", ""),
    "tailored_shorts": ("Pleated tailored shorts", "Pileli kumaş şort", "hot"),
    "tank": ("Ribbed tank", "Fitilli atlet", "hot"),
    "tie": ("Slim tie", "İnce kravat", ""),
    "tights": ("Fine tights", "İnce külotlu çorap", "f cold"),
    "tote": ("Soft leather tote", "Yumuşak deri büyük çanta", ""),
    "track_jacket": ("Track jacket", "Eşofman üstü ceket", ""),
    "trousers": ("Straight trousers", "Düz kesim kumaş pantolon", ""),
    "tshirt": ("Plain cotton tee", "Düz pamuklu tişört", ""),
    "turtleneck": ("Fine ribbed turtleneck", "İnce fitilli balıkçı yaka", "cold"),
    "vneck_knit": ("Fine V-neck knit", "İnce V yaka triko", ""),
    "waistcoat": ("Tailored waistcoat", "Kesimli yelek", ""),
    "watch": ("Slim watch", "İnce saat", ""),
    "wide_belt": ("Wide leather belt", "Kalın deri kemer", "f"),
    "wide_joggers": ("Wide sweat trousers", "Bol eşofman altı", ""),
    "wide_trousers": ("Fluid wide trousers", "Dökümlü bol pantolon", ""),
    "windbreaker": ("Hooded windbreaker", "Kapüşonlu rüzgârlık", ""),
    "work_boots": ("Lace-up work boots", "Bağcıklı iş botu", ""),
    "work_jacket": ("Canvas work jacket", "Kanvas iş ceketi", ""),
    "zip_hoodie": ("Zip hoodie", "Fermuarlı kapüşonlu", ""),
    "layered_tee": ("Tee over a long sleeve", "Uzun kollu üstüne tişört", ""),
    "rugby_shirt": ("Heavy cotton rugby shirt", "Kalın pamuklu rugby tişörtü", ""),
    "flannel_shirt": ("Brushed flannel shirt", "Yumuşak oduncu gömleği", ""),
    "striped_polo": ("Open-collar knit polo", "Açık yaka örgü polo", ""),
    "kimono": ("Flowing open kimono", "Dökümlü açık kimono", "f"),
    "lined_boots": ("Fur-cuff suede boots", "Kürk bilekli süet bot", "f cold"),
    "shearling_boots": ("Shearling-lined suede boots", "Kürk astarlı süet bot", "cold"),
    "platform_shearling": ("Platform shearling boots", "Platform tabanlı kürklü bot", "f cold"),
    "shearling_slippers": ("Shearling-lined slippers", "Kürk astarlı süet terlik", ""),
    "skate_shoes": ("Padded skate shoes", "Dolgulu kaykay ayakkabısı", ""),
    "shawl_cardigan": ("Collarless wool cardigan", "Yakasız yün hırka", ""),
    "wide_pleated": ("Wide pleated trousers", "Bol kesim pileli pantolon", ""),
    "suede_loafers": ("Soft suede loafers", "Yumuşak süet loafer", ""),
    "bit_loafers": ("Metal-bit loafers", "Metal tokalı loafer", ""),
    "moccasins": ("Laced suede moccasins", "Bağcıklı süet mokasen", ""),
    "steel_watch": ("Steel bracelet watch", "Çelik kordonlu saat", ""),
    "tinted_glasses": ("Tortoise light-lens glasses", "Kaplumbağa desen açık camlı gözlük", ""),
}
_WORN = {
    "minimal": """
        bottom: wide_pleated
        outer: shawl_cardigan
        shoes: suede_loafers moccasins
        accessory: steel_watch""",
    "classic": """
        top: sweater_vest
        bottom: wide_pleated
        outer: shawl_cardigan
        shoes: bit_loafers suede_loafers
        accessory: tinted_glasses""",
    "sporty": """
        shoes: platform_shearling shearling_slippers""",
    "casual": """
        top: layered_tee rugby_shirt flannel_shirt striped_polo henley
        outer: puffer
        shoes: lined_boots skate_shoes shearling_boots platform_shearling shearling_slippers moccasins suede_loafers
        accessory: steel_watch""",
    "streetwear": """
        top: layered_tee flannel_shirt
        shoes: skate_shoes shearling_boots platform_shearling shearling_slippers""",
    "old_money": """
        top: striped_polo rugby_shirt tshirt
        bottom: wide_pleated
        outer: shawl_cardigan leather_jacket
        shoes: bit_loafers
        accessory: steel_watch""",
    "clean": """
        top: polo linen_shirt oversize_tee henley knit_polo vneck_knit camisole crop_tee longsleeve off_shoulder cable_knit
        bottom: pleated_trousers chinos linen_pants wide_trousers baggy_jeans wide_joggers denim_mini ruffle_mini denim_shorts wide_pleated
        outer: jacket leather_jacket cardigan puffer
        shoes: runners court_sneakers sandals boots lined_boots shearling_boots platform_shearling shearling_slippers suede_loafers
        accessory: belt sunglasses eyeglasses crossbody cap bracelet necklace scarf steel_watch""",
    "stockholm": """
        top: linen_shirt polo cable_knit half_zip knit_polo hoodie ruffle_blouse longsleeve sweatshirt vneck_knit off_shoulder rugby_shirt striped_polo layered_tee
        bottom: linen_pants shorts pleated_trousers slim_jeans chinos baggy_jeans denim_shorts ruffle_mini denim_mini flared_jeans wide_pleated
        outer: jacket overshirt gilet work_jacket peacoat cardigan puffer shawl_cardigan
        shoes: sandals runners boots slouch_boots heeled_boots lined_boots shearling_boots shearling_slippers platform_shearling moccasins
        accessory: belt cap watch bag tote necklace tinted_glasses""",
    "downtown": """
        top: camp_shirt oversize_tee sweatshirt shirt hoodie knit henley ruffle_blouse blouse camisole longsleeve off_shoulder zip_hoodie cable_knit layered_tee flannel_shirt
        bottom: long_denim_shorts denim_shorts denim_mini flared_jeans
        outer: suede_jacket puffer
        shoes: high_tops court_sneakers boots runners work_boots slouch_boots ballet_flats skate_shoes moccasins bit_loafers
        accessory: backpack messenger_bag tie cap beanie scarf necklace tote wide_belt tights eyeglasses""",
    "vintage": """
        top: tshirt linen_shirt shirt knit turtleneck rugby_shirt flannel_shirt striped_polo
        bottom: linen_pants long_denim_shorts cargo tailored_shorts trousers baggy_jeans wide_pleated
        outer: blazer coat
        shoes: high_tops boots sneakers oxfords bit_loafers moccasins
        accessory: bag crossbody cap tie scarf tinted_glasses steel_watch""",
    "starboy": """
        top: polo knit half_zip hoodie shirt turtleneck
        bottom: jeans wide_trousers linen_pants athletic_shorts trousers wide_pleated
        outer: coat
        shoes: sneakers loafers court_sneakers bit_loafers
        accessory: belt eyeglasses cap watch tie steel_watch""",
    "techwear": """
        top: oversize_tee camp_shirt hoodie
        outer: jacket windbreaker
        shoes: sneakers court_sneakers chunky_sneakers
        accessory: watch crossbody beanie""",
    "y2k": """
        top: camp_shirt tank tshirt longsleeve polo sweatshirt waistcoat shirt henley layered_tee
        bottom: athletic_shorts jeans
        outer: leather_jacket
        shoes: high_tops court_sneakers slides loafers sneakers boots skate_shoes shearling_boots
        accessory: watch belt ring beanie tie""",
    "elegant": """
        top: tshirt knit_polo vneck_knit knit half_zip linen_shirt striped_polo
        bottom: wide_trousers wide_pleated
        outer: leather_jacket suede_jacket shawl_cardigan
        shoes: sneakers bit_loafers suede_loafers
        accessory: sunglasses bag steel_watch tinted_glasses""",
    "coastal": """
        top: tank waistcoat knit longsleeve vneck_knit shirt turtleneck half_zip
        bottom: wide_trousers trousers chinos
        outer: jacket blazer peacoat kimono
        shoes: mules clogs boots suede_loafers
        accessory: belt clutch bag shoulder_bag scarf beanie cap""",
    "tomboy_chic": """
        top: tshirt tank knit sweatshirt half_zip sweater_vest turtleneck
        bottom: pleated_trousers cargo jeans wide_pleated
        outer: blazer denim_jacket track_jacket leather_jacket
        shoes: chunky_sneakers boots work_boots bit_loafers
        accessory: bag shoulder_bag steel_watch""",
    "boho_chic": """
        top: blouse camisole tank longsleeve turtleneck
        bottom: jeans
        outer: leather_jacket suede_jacket kimono
        shoes: clogs knee_boots work_boots
        accessory: straw_bag belt bag scarf""",
    "chic": """
        top: tank camisole polo longsleeve turtleneck
        bottom: tailored_shorts wide_trousers maxi_skirt pleated_skirt baggy_jeans
        outer: cardigan
        shoes: sandals sneakers heels bit_loafers
        accessory: belt tote bag beret tights scarf tinted_glasses""",
    "mob_wife": """
        top: tank camisole high_neck_tank
        bottom: wide_trousers maxi_skirt
        one_piece: slip_dress
        shoes: mules heeled_boots
        accessory: wide_belt clutch bag silk_scarf belt gloves""",
    "frugal_chic": """
        top: linen_shirt high_neck_tank knit camisole sweater_vest turtleneck
        bottom: maxi_skirt pleated_trousers wide_trousers linen_pants
        outer: suede_jacket
        shoes: sandals court_sneakers
        accessory: straw_bag bag shoulder_bag scarf""",
    "romantic": """
        top: blouse camisole off_shoulder turtleneck cable_knit
        bottom: maxi_skirt mini_skirt wide_trousers
        shoes: sandals knee_boots
        accessory: bag straw_bag belt scarf tights""",
    "dark_academia": """
        top: polo tank tshirt waistcoat blouse vneck_knit ruffle_blouse knit
        bottom: tailored_shorts wide_trousers maxi_skirt baggy_jeans mini_skirt
        outer: cardigan
        shoes: boots knee_boots
        accessory: belt bag silk_scarf shoulder_bag tie scarf""",
}
WORN_PIECES: dict[str, dict[str, list[P]]] = {
    style: {slot.strip(): [(t, *_COMMON[t]) for t in types.split()]
            for slot, types in (line.split(":") for line in text.strip().splitlines())}
    for style, text in _WORN.items()
}

STYLE_WORDS_MORE = {
    "tr": {"clean": "temiz ve bakımlı", "stockholm": "İskandinav", "downtown": "şehirli", "vintage": "vintage", "starboy": "starboy",
           "techwear": "teknik", "y2k": "2000'ler", "elegant": "şık", "coastal": "sahil", "tomboy_chic": "maskülen şık",
           "boho_chic": "bohem", "chic": "Paris şıklığı", "mob_wife": "gösterişli", "frugal_chic": "az ve öz", "romantic": "romantik",
           "dark_academia": "dark academia"},
    "en": {"clean": "clean", "stockholm": "Scandinavian", "downtown": "downtown", "vintage": "vintage", "starboy": "starboy",
           "techwear": "techwear", "y2k": "Y2K", "elegant": "elegant", "coastal": "coastal", "tomboy_chic": "tomboy chic",
           "boho_chic": "boho", "chic": "chic", "mob_wife": "glamorous", "frugal_chic": "frugal chic", "romantic": "romantic",
           "dark_academia": "dark academia"},
}
