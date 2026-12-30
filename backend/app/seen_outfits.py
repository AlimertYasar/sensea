"""Outfits people wear in each style, with the colour of every piece: what goes with what, and in which colours.

Noted by hand in December 2026 while researching the styles (about 900 outfits). Only garment types and plain colour words
are kept; no picture, person or brand. `outfit_pairs` learns from it which pieces are worn together, `style_colors` which
colours. Colour words are resolved by style_colors.CLOTH (denim: light, mid, dark).
"""

from __future__ import annotations

from .catalog import BAGS, GARMENTS

Worn = tuple[tuple[str, str], ...]  # (garment type, colour word), ...

_SEEN = """
= casual menswear
half_zip:sand jeans:mid sneakers:white
tshirt:white jacket:black jeans:light sneakers:white
half_zip:cream jeans:mid sneakers:white
half_zip:navy jeans:mid sneakers:white
half_zip:navy baggy_jeans:light sneakers:white backpack:black
tshirt:white suede_jacket:camel slim_jeans:dark sneakers:white
hoodie:grey suede_jacket:brown jeans:light sneakers:black cap:navy
knit_polo:taupe jeans:mid sneakers:white
tshirt:white overshirt:olive jeans:mid sneakers:white
tshirt:white overshirt:sage jeans:mid sneakers:white belt:brown
tshirt:white blazer:grey jeans:mid sneakers:white
knit:olive jeans:dark sneakers:white
knit:brown jeans:light sneakers:white belt:brown
half_zip:black jeans:light sneakers:white
knit:navy jeans:charcoal runners:white
tshirt:cream jacket:navy jeans:light runners:grey tote:olive
half_zip:brown slim_jeans:dark sneakers:white bag:brown
half_zip:oat jeans:mid sneakers:white backpack:navy
hoodie:black denim_jacket:dark baggy_jeans:light moccasins:tan eyeglasses:black
= casual womenswear
half_zip:brown baggy_jeans:mid court_sneakers:white belt:brown bag:brown
sweatshirt:grey baggy_jeans:mid court_sneakers:white bag:black
tshirt:black baggy_jeans:light sneakers:white belt:black shoulder_bag:black
knit:cream baggy_jeans:light sneakers:white belt:brown bag:brown
half_zip:cream baggy_jeans:charcoal sneakers:white shoulder_bag:brown
tshirt:sage cardigan:cream jeans:mid court_sneakers:tan
cardigan:brown jeans:mid court_sneakers:cream bag:brown
shirt:butter baggy_jeans:charcoal ballet_flats:cream bag:cream
knit:rust jeans:dark sneakers:white bag:burgundy
cable_knit:cream slim_jeans:dark heeled_boots:tan belt:brown
longsleeve:white baggy_jeans:dark shoulder_bag:black boots:black
knit:oat jeans:mid sneakers:white bag:tan
shirt:white slim_jeans:mid sneakers:white crossbody:brown belt:brown
tshirt:cream jeans:light sandals:cognac tote:cognac
turtleneck:black slim_jeans:dark heeled_boots:black bag:black belt:black
knit:brown baggy_jeans:mid sneakers:white
turtleneck:black baggy_jeans:dark heeled_boots:black bag:black belt:black
knit:navy baggy_jeans:mid sneakers:white tote:navy
tshirt:white jeans:light sneakers:white shoulder_bag:black
knit:cream slim_jeans:dark sneakers:white bag:cognac
knit:burgundy baggy_jeans:black sneakers:white bag:black
tshirt:white cardigan:taupe jeans:grey court_sneakers:taupe tote:taupe
shirt:sand jeans:light sneakers:sand tote:cream
knit:taupe jeans:dark court_sneakers:white crossbody:sand
tshirt:white blazer:camel jeans:light sneakers:white bag:black
tshirt:black blazer:black baggy_jeans:light court_sneakers:black bag:black
knit:brown baggy_jeans:light sneakers:white bag:brown belt:brown
rugby_shirt:forest baggy_jeans:mid runners:white bag:burgundy belt:brown
= sporty menswear
tshirt:black wide_joggers:grey runners:grey
tshirt:grey athletic_shorts:black sneakers:white
tshirt:taupe track_jacket:navy joggers:navy runners:black
hoodie:navy wide_joggers:grey runners:white cap:black
sweatshirt:grey gilet:navy joggers:navy runners:white
half_zip:grey wide_joggers:charcoal runners:white sunglasses:black
hoodie:grey joggers:black runners:black
tshirt:white track_jacket:navy joggers:navy sneakers:white
hoodie:olive wide_joggers:olive runners:cream
tank:sage athletic_shorts:black runners:white duffel:black
half_zip:charcoal wide_joggers:charcoal runners:white
tshirt:grey joggers:grey runners:grey duffel:grey
tshirt:white track_jacket:sage wide_joggers:sage runners:cream
zip_hoodie:grey wide_joggers:navy sneakers:grey
sweatshirt:forest athletic_shorts:sand runners:cream cap:forest duffel:cream
half_zip:grey joggers:black runners:black
tshirt:cream athletic_shorts:black runners:white duffel:black
zip_hoodie:lblue joggers:navy runners:white
hoodie:navy wide_joggers:grey court_sneakers:grey cap:cream
tshirt:white track_jacket:cream wide_joggers:cream runners:grey
tshirt:navy athletic_shorts:black runners:white
tshirt:charcoal wide_joggers:sand runners:cream cap:taupe
half_zip:brown wide_joggers:grey court_sneakers:grey cap:cream
longsleeve:forest athletic_shorts:black runners:white cap:black
sweatshirt:grey bomber:navy joggers:navy runners:grey
sweatshirt:charcoal jersey_shorts:grey runners:grey cap:charcoal
tshirt:sand athletic_shorts:olive runners:white
hoodie:black athletic_shorts:black runners:white duffel:black
tshirt:black windbreaker:forest joggers:black runners:cream cap:forest
hoodie:grey gilet:black joggers:black runners:white
hoodie:grey joggers:black runners:black crossbody:black
= sporty womenswear
tank:black track_jacket:sand leggings:black sneakers:white
longsleeve:white gilet:black leggings:black runners:white crossbody:black
tshirt:white windbreaker:navy shorts:charcoal runners:white crossbody:black
longsleeve:black leggings:black runners:white cap:charcoal tote:black
sweatshirt:sage wide_joggers:sage sneakers:white
tank:white wide_joggers:black sneakers:white
half_zip:black wide_joggers:black sneakers:white
sweatshirt:grey leggings:burgundy runners:grey cap:burgundy
sweatshirt:charcoal joggers:charcoal runners:white tote:brown
hoodie:grey leggings:black runners:grey cap:black
zip_training_top:cream leggings:black runners:white shoulder_bag:black
half_zip:grey leggings:black runners:white cap:black shoulder_bag:black
sweatshirt:white leggings:black runners:white cap:sand bag:black
longsleeve:forest gilet:black leggings:black runners:white cap:black
half_zip:navy wide_joggers:navy sneakers:white bag:black
hoodie:sand joggers:tan sneakers:white
half_zip:white wide_joggers:black runners:grey tote:black
hoodie:grey leggings:black sneakers:white cap:black crossbody:black
sweatshirt:white wide_joggers:forest court_sneakers:white
tank:navy wide_joggers:cream sneakers:cream
tank:white zip_hoodie:grey wide_joggers:grey runners:grey shoulder_bag:grey
zip_hoodie:charcoal wide_joggers:charcoal runners:white
sweatshirt:black leggings:black runners:grey cap:black
tank:white wide_joggers:navy sneakers:white
tank:black shirt:white leggings:black runners:cream cap:black tote:taupe
zip_training_top:cream shorts:navy runners:cream cap:cream tote:cream
tshirt:white joggers:charcoal sneakers:white duffel:black
tank:navy zip_training_top:forest joggers:black sneakers:forest duffel:forest
half_zip:cream leggings:brown runners:cream tote:brown
tshirt:taupe puffer:taupe leggings:black runners:white cap:cream
= old_money menswear
knit:navy pleated_trousers:cream loafers:brown belt:brown watch:brown sunglasses:black
knit:forest chinos:sand loafers:brown belt:brown
shirt:lblue pleated_trousers:cream loafers:brown belt:brown
polo:cream blazer:forest pleated_trousers:white loafers:brown belt:brown
linen_shirt:olive linen_pants:cream loafers:brown bag:brown belt:brown
vneck_knit:navy pleated_trousers:cream loafers:brown belt:brown
turtleneck:cream coat:sand pleated_trousers:brown oxfords:brown belt:brown
shirt:black pleated_trousers:sand loafers:black belt:black
knit_polo:brown pleated_trousers:cream loafers:brown
polo:cream pleated_trousers:brown sneakers:white
polo:white trousers:black sneakers:white
knit:charcoal coat:black trousers:charcoal loafers:black
knit_polo:taupe chinos:cream loafers:taupe
half_zip:navy pleated_trousers:grey loafers:black tie:burgundy bag:black
knit_polo:brown pleated_trousers:cream loafers:brown belt:brown
knit_polo:sand chinos:white loafers:brown belt:brown
linen_shirt:lblue pleated_trousers:cream loafers:black belt:black
shirt:black chinos:cream loafers:black belt:black
knit_polo:cream pleated_trousers:brown loafers:brown belt:brown
half_zip:navy pleated_trousers:black sneakers:white
shirt:white db_blazer:black trousers:black oxfords:black tie:black
shirt:white pleated_trousers:sand loafers:brown belt:brown
shirt:white waistcoat:black trousers:black oxfords:black tie:black
knit_polo:olive pleated_trousers:cream loafers:black belt:black
knit_polo:cream linen_pants:white loafers:brown belt:brown
half_zip:oat wide_trousers:oat sneakers:white
shirt:white pleated_trousers:black loafers:black belt:brown
knit_polo:sand pleated_trousers:brown loafers:white
shirt:lblue chinos:cream loafers:brown belt:brown
polo:navy chinos:sand loafers:brown belt:brown
knit_polo:rust pleated_trousers:sand loafers:black belt:brown
half_zip:cream pleated_trousers:charcoal oxfords:black tie:black
half_zip:navy trousers:black loafers:black eyeglasses:black
half_zip:sand wide_pleated:cream suede_loafers:taupe steel_watch:gold tinted_glasses:brown
shirt:white sweater_vest:taupe wide_pleated:black loafers:black steel_watch:grey tinted_glasses:brown
tshirt:white shawl_cardigan:black wide_pleated:sand bit_loafers:brown watch:brown tinted_glasses:brown
shirt:white db_blazer:brown trousers:brown loafers:black tie:lblue
polo:black leather_jacket:black trousers:black loafers:black sunglasses:black
= old_money womenswear
knit_polo:black wide_trousers:white bag:brown heels:white belt:brown
shirt:sand wide_trousers:black heels:sand shoulder_bag:brown belt:black
off_shoulder:brown wide_trousers:cream heels:sand
knit:brown wide_trousers:brown heels:brown
waistcoat:white wide_trousers:white sandals:brown bag:cognac
turtleneck:black coat:charcoal wide_trousers:charcoal heeled_boots:black bag:black belt:black
shirt:lblue cardigan:cream maxi_skirt:cream heels:lblue bag:cream belt:brown
high_neck_tank:white wide_trousers:cream loafers:brown bag:cream belt:brown
waistcoat:sand turtleneck:cream wide_trousers:sand heels:white bag:cream
knit_polo:cream wide_trousers:cream loafers:brown bag:brown belt:brown
tank:white blazer:taupe wide_trousers:white sandals:cognac bag:cognac belt:brown
camisole:black blazer:black wide_trousers:black belt:black heels:black
blouse:white wide_trousers:taupe sandals:brown bag:cream belt:black
blouse:cream wide_trousers:brown heels:cream bag:brown belt:brown
camisole:cream wide_trousers:brown heels:taupe bag:taupe
cardigan:black maxi_skirt:cream heels:cream bag:black
shirt:white blazer:taupe trousers:black heels:black belt:black
knit:tan pencil_skirt:cream heels:brown bag:brown belt:brown
turtleneck:cream coat:burgundy wide_trousers:white heels:burgundy bag:burgundy belt:burgundy
turtleneck:cream coat:tan maxi_skirt:brown heels:brown bag:brown
shirt:brown wide_trousers:white bag:burgundy heels:black belt:black
high_neck_tank:cream maxi_skirt:tan heels:cream bag:brown
high_neck_tank:white wide_trousers:taupe heels:black bag:black belt:black
vneck_knit:navy shirt:white wide_trousers:cream loafers:cream bag:cream
blazer:taupe mini_skirt:taupe heels:black bag:black tights:black
cardigan:black wide_trousers:white heels:cream bag:black silk_scarf:cream belt:black
off_shoulder:brown wide_trousers:cream heels:brown bag:brown belt:brown
turtleneck:cream blazer:cream wide_trousers:cream bag:burgundy
high_neck_tank:brown blazer:brown wide_trousers:cream heels:brown bag:brown belt:brown
off_shoulder:white wide_trousers:brown bag:cognac heels:brown
knit:brown maxi_skirt:cream boots:burgundy bag:burgundy belt:brown
turtleneck:cream coat:taupe wide_trousers:cream bag:taupe heels:cream
blouse:cream blazer:olive wide_trousers:olive bag:brown belt:brown heels:brown
waistcoat:taupe blouse:white trousers:charcoal bag:brown
turtleneck:cream coat:brown trousers:brown scarf:brown boots:brown
= classic menswear
vneck_knit:charcoal shirt:lblue tie:navy trousers:grey oxfords:brown belt:brown
shirt:white blazer:black trousers:black oxfords:black tie:navy
vneck_knit:navy shirt:white pleated_trousers:charcoal loafers:brown
turtleneck:charcoal blazer:taupe trousers:black chelsea:black belt:black
shirt:white blazer:grey trousers:navy belt:brown loafers:brown
half_zip:navy shirt:lblue chinos:sand loafers:brown belt:brown
half_zip:navy shirt:lblue trousers:navy oxfords:cognac
half_zip:black pleated_trousers:charcoal loafers:black tie:grey belt:black
sweater_vest:navy shirt:lblue pleated_trousers:charcoal boots:black belt:black
turtleneck:black blazer:sand trousers:black oxfords:black
vneck_knit:brown blazer:charcoal shirt:white trousers:charcoal belt:brown
half_zip:brown trousers:charcoal tie:brown belt:black bag:black
half_zip:black trousers:black sneakers:white tie:black
knit:burgundy shirt:lblue pleated_trousers:charcoal loafers:black
cable_knit:tan pleated_trousers:taupe tie:brown loafers:brown
vneck_knit:brown pleated_trousers:charcoal tie:charcoal loafers:black bag:brown
turtleneck:black blazer:grey trousers:charcoal chelsea:black
shirt:navy blazer:taupe trousers:navy loafers:brown belt:brown
half_zip:taupe trousers:charcoal sneakers:white
shirt:white blazer:sand trousers:navy oxfords:brown belt:brown
half_zip:forest pleated_trousers:charcoal tie:navy bag:black
knit_polo:navy trousers:charcoal oxfords:black
knit:black shirt:white trousers:charcoal watch:grey
turtleneck:cream blazer:navy trousers:grey oxfords:black
half_zip:taupe trousers:black tie:black oxfords:brown belt:brown
shirt:white blazer:tan trousers:navy loafers:brown
shirt:white blazer:grey trousers:black oxfords:black tie:black
shirt:white leather_jacket:brown pleated_trousers:brown tie:brown belt:brown
shirt:black trousers:grey belt:black loafers:black
turtleneck:cream coat:sand trousers:brown belt:brown oxfords:brown
turtleneck:black blazer:brown trousers:charcoal chelsea:black
shirt:white knit:burgundy jeans:dark sneakers:burgundy
half_zip:taupe trousers:black sneakers:white
shirt:lblue knit:navy jeans:mid boots:brown bag:cognac
tshirt:white knit:forest chinos:sand sneakers:cream
shirt:lblue knit:charcoal jeans:dark loafers:black
shirt:white knit:brown chinos:sand loafers:brown belt:brown cap:brown
knit_polo:brown trousers:sand bag:brown
henley:navy jeans:dark
knit:brown cargo:olive sneakers:black cap:brown
vneck_knit:taupe shirt:white jeans:dark boots:brown tie:burgundy cap:black
knit:black trousers:charcoal
shirt:olive trousers:charcoal belt:brown bag:black
tshirt:white trousers:navy loafers:black
tshirt:white suede_jacket:camel trousers:brown boots:brown belt:brown
turtleneck:navy jeans:light loafers:navy
tshirt:white coat:navy jeans:mid loafers:brown
half_zip:forest trousers:navy loafers:black
sweatshirt:forest baggy_jeans:light sneakers:white tote:forest
tshirt:white jacket:taupe trousers:black sneakers:white
knit:grey trousers:black loafers:burgundy scarf:brown
= classic womenswear
knit:cream blazer:brown pencil_skirt:cream heels:tan bag:brown belt:brown
shirt:lblue blazer:navy wide_trousers:charcoal heels:black bag:black belt:black
turtleneck:black coat:camel wide_trousers:black heeled_boots:black bag:black belt:black
tshirt:white blazer:taupe trousers:charcoal loafers:tan bag:brown belt:brown
knit:taupe wide_trousers:black heels:black bag:black belt:black
longsleeve:black wide_trousers:charcoal heels:black shoulder_bag:black belt:black
tshirt:black blazer:taupe trousers:black heels:black belt:black
camisole:black blazer:sand wide_trousers:cream heels:cream belt:black
turtleneck:navy wide_trousers:sand heels:navy tote:navy belt:tan
knit:oat pencil_skirt:taupe heels:brown clutch:black
knit:taupe shirt:white wide_trousers:brown heels:cream bag:brown belt:brown
shirt:blue wide_trousers:cream bag:brown belt:brown heels:brown
shirt:white blazer:olive wide_trousers:cream heels:taupe bag:brown
shirt:lblue cardigan:cream maxi_skirt:cream heels:lblue bag:cream
blouse:cream blazer:oat wide_trousers:oat bag:taupe
blazer:black skirt:blush heels:black bag:black
turtleneck:black blazer:brown wide_trousers:black bag:black belt:black
knit:burgundy wide_trousers:brown heels:burgundy shoulder_bag:brown belt:brown
blouse:burgundy wide_trousers:cream heels:burgundy bag:burgundy belt:burgundy
knit:brown shirt:white wide_trousers:taupe bag:black belt:brown loafers:brown
camisole:cream blazer:brown wide_trousers:cream heels:tan belt:tan
shirt:white blazer:navy trousers:sand loafers:cognac bag:cognac belt:cognac
blouse:cream pencil_skirt:taupe heels:tan bag:taupe
tshirt:black blazer:tan trousers:black loafers:black tote:black belt:black
high_neck_tank:black wide_trousers:black bag:black belt:black heels:black
blouse:cream maxi_skirt:black heels:black bag:black
camisole:black blazer:taupe wide_trousers:black heels:black bag:black
turtleneck:cream trousers:oat heels:black bag:black belt:black
knit_dress:black blazer:sand heels:black tote:black
dress:grey heels:tan bag:tan belt:cognac
= minimal menswear
knit:forest chinos:sand sneakers:cream
half_zip:black trousers:charcoal sneakers:white tie:black
turtleneck:black jacket:charcoal wide_trousers:black sneakers:white
shirt:charcoal wide_trousers:black sneakers:white
cable_knit:taupe wide_trousers:black sneakers:white
tshirt:white pleated_trousers:charcoal loafers:black belt:black
polo:white trousers:black sneakers:white
tshirt:olive pleated_trousers:black belt:black loafers:black
knit:forest chinos:sand loafers:brown
half_zip:navy chinos:sand sneakers:white watch:black
tshirt:white jacket:brown jeans:black sneakers:white
knit:black wide_trousers:brown court_sneakers:cream
tshirt:white jacket:charcoal wide_trousers:black sneakers:white crossbody:black
knit:cream leather_jacket:brown jeans:black sneakers:white watch:grey
knit:navy trousers:charcoal sneakers:white tote:cream
half_zip:black wide_trousers:charcoal loafers:black
knit:cream jacket:forest chinos:sand sneakers:white belt:brown bag:brown
half_zip:charcoal wide_trousers:black sneakers:black
knit:brown trousers:olive court_sneakers:cream
half_zip:burgundy trousers:black sneakers:white
half_zip:navy pleated_trousers:sand sneakers:cream
half_zip:charcoal trousers:cream sneakers:white cap:charcoal
knit:taupe trousers:black court_sneakers:white
vneck_knit:navy pleated_trousers:cream loafers:brown
knit:cream shirt:white wide_trousers:black loafers:black belt:black
tshirt:black pleated_trousers:grey loafers:black belt:black
tshirt:black jacket:black baggy_jeans:black sneakers:white
tshirt:white jacket:navy chinos:sand sneakers:white
henley:cream trousers:black sneakers:black
knit:olive wide_trousers:brown loafers:black bag:brown
tshirt:black wide_pleated:black belt:black steel_watch:grey
knit:grey wide_pleated:black belt:black steel_watch:grey
= minimal womenswear
half_zip:charcoal wide_trousers:black runners:white shoulder_bag:black
tshirt:black pleated_trousers:grey loafers:black belt:black
shirt:white jeans:mid loafers:brown tote:cognac belt:black
shirt:white wide_trousers:taupe sneakers:white shoulder_bag:black belt:brown
tank:white wide_trousers:cream sandals:brown
high_neck_tank:black wide_trousers:cream sandals:brown shoulder_bag:black belt:brown
tshirt:navy pleated_trousers:taupe crossbody:black belt:black loafers:black
tshirt:black wide_trousers:black shoulder_bag:black belt:black heels:black
waistcoat:navy wide_trousers:cream bag:white sneakers:white
longsleeve:cream wide_trousers:black shoulder_bag:black
knit:black shirt:white leggings:black boots:black bag:black
knit:black shirt:white trousers:grey sneakers:white bag:black
high_neck_tank:black pleated_trousers:black bag:black belt:black heels:black
tshirt:black blazer:grey wide_trousers:black sneakers:white bag:grey
turtleneck:black blazer:charcoal wide_trousers:black heels:black
knit:blush wide_trousers:brown heeled_boots:brown
knit_polo:black wide_trousers:white belt:brown bag:brown
tshirt:white wide_trousers:sand sneakers:cream shoulder_bag:black belt:brown
tank:white shirt:blue wide_trousers:oat tote:taupe sneakers:white
knit:taupe wide_trousers:cream sneakers:white shoulder_bag:brown
high_neck_tank:black wide_trousers:taupe sandals:black bag:black
knit:cream wide_trousers:black heels:burgundy shoulder_bag:burgundy
sweatshirt:black wide_trousers:charcoal sneakers:black belt:black
tshirt:white overshirt:olive jeans:dark sneakers:black tote:cream
tshirt:navy jeans:white sneakers:white tote:cream
tshirt:white cardigan:taupe trousers:oat sneakers:white bag:cream
shirt:brown trousers:cream belt:brown loafers:brown
tshirt:white blazer:navy jeans:dark tote:cream loafers:black
hoodie:navy wide_joggers:grey sneakers:white
blouse:taupe wide_trousers:taupe sandals:brown
= streetwear menswear
tshirt:white zip_hoodie:black baggy_jeans:grey sneakers:white
tshirt:white track_jacket:black cargo:black high_tops:black
tshirt:white overshirt:sand cargo:sand sneakers:white
tshirt:black suede_jacket:brown baggy_jeans:dark skate_shoes:cream
tshirt:white track_jacket:black baggy_jeans:black high_tops:black
tshirt:white zip_hoodie:black wide_joggers:black sneakers:white
oversize_tee:black varsity:grey cargo:black high_tops:black
hoodie:sand cargo:sand sneakers:white
sweatshirt:black baggy_jeans:black sneakers:white beanie:black
sweatshirt:charcoal baggy_jeans:dark sneakers:white
hoodie:black cargo:charcoal sneakers:white
hoodie:black denim_jacket:black cargo:black high_tops:black
hoodie:black cargo:olive sneakers:white
layered_tee:black cargo:black high_tops:black
tshirt:navy joggers:black sneakers:white
tshirt:grey baggy_jeans:light runners:grey
sweatshirt:tan cargo:black sneakers:white
oversize_tee:sand cargo:sand sneakers:white
polo:black baggy_jeans:mid skate_shoes:black
hoodie:burgundy baggy_jeans:black sneakers:grey
shirt:white leather_jacket:black baggy_jeans:black sneakers:white tie:black
hoodie:brown baggy_jeans:sand sneakers:white
hoodie:cream cargo:olive sneakers:white
tshirt:white zip_hoodie:grey wide_joggers:grey sneakers:white
tshirt:black jacket:black baggy_jeans:black sneakers:white
tshirt:black varsity:navy baggy_jeans:dark high_tops:black cap:black
hoodie:black leather_jacket:black cargo:black high_tops:black
layered_tee:charcoal cargo:black sneakers:white
jersey:black baggy_jeans:black work_boots:camel
tshirt:white zip_hoodie:black cargo:olive high_tops:black backpack:black
layered_tee:brown cargo:black sneakers:white
hoodie:oat baggy_jeans:taupe sneakers:cream
= streetwear womenswear
longsleeve:white cargo:charcoal work_boots:camel belt:white
tshirt:black jacket:black baggy_jeans:charcoal high_tops:black beanie:black
tank:black jacket:charcoal cargo:charcoal sneakers:black belt:black
tshirt:white leather_jacket:burgundy baggy_jeans:mid sneakers:white tie:burgundy
layered_tee:black baggy_jeans:charcoal sneakers:black shoulder_bag:black belt:black
crop_tee:black cardigan:olive cargo:black sneakers:white shoulder_bag:black
crop_tee:olive cargo:dark sneakers:white belt:black
tshirt:white zip_hoodie:black baggy_jeans:mid sneakers:white
jersey:navy baggy_jeans:light skate_shoes:black
camisole:black baggy_jeans:mid sneakers:white
camisole:burgundy wide_joggers:grey runners:grey
tshirt:black zip_hoodie:black baggy_jeans:black sneakers:white
crop_tee:black wide_joggers:black sneakers:white
crop_tee:white baggy_jeans:mid work_boots:camel cap:navy
zip_hoodie:white baggy_jeans:mid sneakers:white
jersey:navy baggy_jeans:light sneakers:white shoulder_bag:black
knit:navy baggy_jeans:mid sneakers:white tote:navy
tank:white baggy_jeans:mid sneakers:white backpack:black
tshirt:burgundy baggy_jeans:charcoal sneakers:white shoulder_bag:burgundy
tank:brown wide_trousers:brown sneakers:white cap:brown crossbody:brown
tshirt:white leather_jacket:burgundy baggy_jeans:light sneakers:white belt:black
jersey:black cargo:black sneakers:white cap:black shoulder_bag:black
off_shoulder:taupe baggy_jeans:charcoal sneakers:white shoulder_bag:taupe
polo:navy baggy_jeans:light skate_shoes:black tie:burgundy
tank:cream wide_joggers:grey tote:grey sneakers:white
crop_tee:white baggy_jeans:light sneakers:cream
tank:white baggy_jeans:charcoal sneakers:white
jersey:white baggy_jeans:charcoal skate_shoes:black shoulder_bag:black
crop_tee:red baggy_jeans:light court_sneakers:white cap:red belt:red
tank:white zip_hoodie:brown cargo:dark sneakers:black
knit:burgundy baggy_jeans:charcoal shoulder_bag:burgundy sneakers:black
rugby_shirt:burgundy baggy_jeans:mid shoulder_bag:brown sneakers:white
= clean menswear
knit:forest chinos:sand sneakers:cream
half_zip:navy chinos:cream sneakers:white tote:sand
half_zip:navy baggy_jeans:dark sneakers:black cap:navy
half_zip:black pleated_trousers:charcoal sneakers:white tie:black
half_zip:taupe wide_trousers:black sneakers:white
tshirt:black pleated_trousers:grey loafers:black belt:black
knit:blue jeans:light sneakers:white
knit:grey jeans:charcoal sneakers:white necklace:grey
polo:white trousers:black sneakers:white
sweatshirt:navy chinos:cream sneakers:white
half_zip:black jeans:mid sneakers:white
half_zip:burgundy trousers:black sneakers:white
knit_polo:cream pleated_trousers:brown sneakers:white
knit:cream shirt:white wide_trousers:black loafers:black
vneck_knit:navy shirt:white pleated_trousers:sand loafers:brown belt:brown
half_zip:navy pleated_trousers:charcoal sneakers:white
knit:black pleated_trousers:cream sneakers:cream belt:black
tshirt:olive pleated_trousers:black belt:black loafers:black
half_zip:brown pleated_trousers:taupe sneakers:white
sweatshirt:burgundy shirt:white jeans:mid sneakers:white
half_zip:cream baggy_jeans:black court_sneakers:black tie:burgundy
hoodie:blue wide_trousers:cream sneakers:white
half_zip:black wide_joggers:black sneakers:white
half_zip:grey wide_trousers:white sneakers:white
knit:navy jeans:light sneakers:white
tshirt:white jacket:grey trousers:charcoal sneakers:white
knit:sand baggy_jeans:charcoal sneakers:cream
henley:cream pleated_trousers:charcoal sneakers:black backpack:black
shirt:lblue pleated_trousers:cream belt:brown loafers:brown
= clean womenswear
tank:white cardigan:grey jeans:charcoal bag:brown
tshirt:navy wide_joggers:cream lined_boots:tan necklace:gold
knit:blush jeans:grey lined_boots:tan
off_shoulder:cream baggy_jeans:mid lined_boots:tan shoulder_bag:burgundy
cable_knit:white jeans:grey court_sneakers:white
camisole:white cardigan:grey baggy_jeans:mid runners:white shoulder_bag:white
off_shoulder:blush wide_joggers:cream sneakers:white
off_shoulder:cream jeans:light court_sneakers:white
longsleeve:blush wide_joggers:cream sneakers:white
longsleeve:navy wide_joggers:grey lined_boots:tan tote:cream cap:navy
tshirt:white knit:oat baggy_jeans:light court_sneakers:cream tote:cream
longsleeve:cream wide_joggers:grey shoulder_bag:brown sneakers:white
cable_knit:cream shirt:white jeans:light shoulder_bag:black sneakers:white
off_shoulder:grey baggy_jeans:light sneakers:white
knit:cream trench:sand jeans:grey court_sneakers:cream scarf:cream
knit:taupe jeans:mid lined_boots:tan shoulder_bag:brown
longsleeve:white jeans:charcoal sneakers:white
off_shoulder:cream wide_trousers:brown loafers:black tote:black
camisole:lblue cardigan:lblue jeans:dark ballet_flats:black shoulder_bag:black
jacket:cream jeans:mid bag:black lined_boots:tan
tank:white shirt:blue wide_trousers:cream tote:taupe sneakers:white
tshirt:navy zip_hoodie:navy jeans:light court_sneakers:navy shoulder_bag:navy
cardigan:cream jeans:grey lined_boots:tan tote:cream scarf:blush
camisole:blush zip_hoodie:grey wide_joggers:grey court_sneakers:white
tshirt:navy zip_hoodie:grey wide_joggers:grey court_sneakers:grey
tshirt:black pleated_trousers:taupe crossbody:black belt:black loafers:black
off_shoulder:white mini_skirt:brown boots:brown shoulder_bag:burgundy
tshirt:white cardigan:grey jeans:light court_sneakers:white
sweatshirt:white baggy_jeans:black sneakers:white
knit:taupe flared_jeans:dark ballet_flats:grey
= stockholm menswear
knit:forest chinos:sand sneakers:cream
tshirt:navy overshirt:olive jeans:mid sneakers:white
half_zip:black jeans:mid sneakers:white
cable_knit:navy jeans:light sneakers:white cap:navy
cable_knit:taupe pleated_trousers:black sneakers:white
rugby_shirt:navy jeans:light sneakers:navy
knit:navy jeans:dark court_sneakers:white
rugby_shirt:navy jeans:dark court_sneakers:navy
knit:brown chinos:sand loafers:brown belt:brown cap:brown
half_zip:navy jeans:mid court_sneakers:white cap:cream
cable_knit:forest chinos:cream sneakers:white
knit:navy jeans:mid court_sneakers:navy
knit:burgundy shirt:white jeans:dark court_sneakers:burgundy
knit:navy chinos:white sneakers:white
tshirt:white jacket:brown chinos:sand sneakers:cream
shirt:lblue jacket:sand chinos:white sneakers:white
knit:navy shirt:lblue jeans:mid bag:cognac boots:brown
overshirt:navy shirt:blue jeans:mid sneakers:white
knit:black jeans:light boots:brown
knit:navy shirt:white pleated_trousers:cream loafers:brown belt:brown
knit:grey jeans:black loafers:burgundy scarf:brown
knit:navy jeans:light sneakers:white scarf:grey cap:navy
half_zip:navy jeans:dark sneakers:white
hoodie:grey jeans:black sneakers:cream belt:black
knit:grey jeans:mid court_sneakers:cream
knit:grey jeans:charcoal sneakers:white
hoodie:navy puffer:navy jeans:white sneakers:white
longsleeve:navy gilet:olive jeans:dark boots:sand
knit_polo:brown jeans:grey court_sneakers:brown
knit:navy gilet:navy jeans:mid sneakers:white
= stockholm womenswear
hoodie:navy flared_jeans:mid bag:black lined_boots:tan scarf:cream
tank:white cardigan:cream flared_jeans:brown shoulder_bag:brown sneakers:white
cable_knit:cream shirt:white jeans:light shoulder_bag:black sneakers:white
cable_knit:burgundy jeans:charcoal shoulder_bag:tan lined_boots:tan
knit:taupe jeans:mid lined_boots:tan shoulder_bag:brown
tshirt:white cardigan:grey jeans:grey lined_boots:tan shoulder_bag:brown
off_shoulder:cream baggy_jeans:mid lined_boots:tan shoulder_bag:burgundy
knit:cream trench:sand jeans:grey court_sneakers:cream scarf:cream
knit:brown flared_jeans:dark bag:brown sneakers:grey
tank:white cardigan:grey jeans:charcoal bag:brown lined_boots:tan
cable_knit:cream jeans:mid lined_boots:tan shoulder_bag:brown
cable_knit:cream peacoat:navy jeans:dark court_sneakers:grey tote:navy scarf:cream
cardigan:oat jeans:grey lined_boots:tan scarf:oat
half_zip:brown puffer:cream baggy_jeans:charcoal lined_boots:tan shoulder_bag:brown
knit:grey jeans:mid sneakers:white
jacket:taupe trousers:black bag:taupe boots:black
cardigan:navy jeans:charcoal court_sneakers:white tote:cream
tshirt:white jeans:dark sneakers:tan bag:brown scarf:tan
longsleeve:brown flared_jeans:dark shoulder_bag:brown boots:brown
jacket:cream jeans:mid bag:black lined_boots:tan
half_zip:navy jeans:white shoulder_bag:brown sneakers:white
off_shoulder:white jeans:light court_sneakers:white
knit:oat jeans:grey court_sneakers:white scarf:cream
knit:navy shirt:lblue baggy_jeans:mid runners:white shoulder_bag:cream
turtleneck:brown coat:brown jeans:light lined_boots:brown bag:brown belt:brown
= downtown menswear
henley:taupe leather_jacket:brown jeans:brown boots:brown
knit:charcoal baggy_jeans:black boots:black
polo:black flared_jeans:dark boots:black
shirt:blue leather_jacket:brown jeans:light belt:brown bag:black
layered_tee:navy trousers:black belt:black
tshirt:charcoal jeans:dark boots:black cap:taupe
longsleeve:grey jeans:dark boots:black
shirt:black leather_jacket:black jeans:dark boots:black
shirt:white leather_jacket:black baggy_jeans:light tie:burgundy
tshirt:white blazer:black jeans:light boots:black cap:black
knit:black trousers:charcoal boots:black
tshirt:white blazer:charcoal jeans:mid boots:black belt:brown
shirt:charcoal leather_jacket:black baggy_jeans:charcoal boots:black
shirt:white leather_jacket:brown jeans:black tie:brown belt:brown
shirt:white suede_jacket:brown flared_jeans:dark boots:brown scarf:black
shirt:forest leather_jacket:brown baggy_jeans:charcoal boots:black
henley:black flared_jeans:black boots:brown belt:black
knit:grey leather_jacket:black baggy_jeans:black boots:black belt:burgundy
tank:black trousers:charcoal boots:burgundy
tshirt:black jacket:olive baggy_jeans:black boots:black
tshirt:cream leather_jacket:brown baggy_jeans:mid sneakers:brown belt:brown
tshirt:brown jacket:grey jeans:dark boots:black
tshirt:white jeans:dark boots:black belt:black
shirt:sand jacket:brown baggy_jeans:dark boots:brown
shirt:charcoal trench:olive baggy_jeans:black boots:brown
turtleneck:black jacket:brown baggy_jeans:black boots:black gloves:black
tshirt:black leather_jacket:brown jeans:dark boots:black
shirt:grey leather_jacket:brown jeans:mid boots:black tote:cream
= downtown womenswear
henley:burgundy jeans:mid
tank:white blazer:brown baggy_jeans:dark boots:black bag:tan belt:brown
longsleeve:burgundy flared_jeans:dark sneakers:white shoulder_bag:black
cable_knit:burgundy tank:white jeans:mid
camisole:burgundy leather_jacket:brown jeans:mid
knit:burgundy denim_skirt:mid tights:black knee_boots:brown
tshirt:burgundy leather_jacket:brown jeans:mid boots:black
off_shoulder:brown jeans:mid boots:brown
longsleeve:brown jeans:mid sneakers:brown shoulder_bag:brown cap:brown
knit:burgundy denim_skirt:light tights:black knee_boots:black shoulder_bag:black
cardigan:navy jeans:light boots:tan shoulder_bag:brown
henley:olive jeans:dark belt:brown shoulder_bag:brown boots:brown
cable_knit:white jeans:mid lined_boots:tan shoulder_bag:brown
tshirt:white leather_jacket:brown jeans:grey lined_boots:tan
henley:navy baggy_jeans:light shoulder_bag:navy
layered_tee:white jeans:mid sneakers:black belt:black
tshirt:burgundy jacket:brown jeans:mid boots:brown
longsleeve:cream denim_shorts:light tights:black lined_boots:brown shoulder_bag:brown
henley:burgundy jeans:dark sneakers:black shoulder_bag:black
knit:brown flared_jeans:mid shoulder_bag:cognac
hoodie:burgundy tshirt:white baggy_jeans:dark sneakers:black
longsleeve:burgundy leather_jacket:black jeans:mid boots:black shoulder_bag:brown
cardigan:brown jacket:brown flared_jeans:mid boots:brown bag:brown scarf:brown
henley:navy tank:white jeans:mid shoulder_bag:black
knit:navy flared_jeans:light sneakers:black
cardigan:brown tank:white baggy_jeans:light sneakers:brown
layered_tee:rust baggy_jeans:dark clogs:tan
= vintage menswear
shirt:cream sweater_vest:olive trousers:brown boots:brown tie:brown belt:brown bag:brown
shirt:white knit:forest trousers:sand loafers:brown belt:brown
tshirt:white denim_jacket:mid trousers:brown loafers:black
shirt:white blazer:brown trousers:taupe loafers:brown bag:brown
knit_polo:forest trousers:brown boots:brown belt:brown
shirt:white knit:brown suede_jacket:brown jeans:grey belt:brown
shirt:lblue sweater_vest:olive trousers:black loafers:black tie:brown
shirt:white coat:charcoal trousers:charcoal boots:black gloves:black
shirt:forest trousers:camel loafers:brown belt:brown
rugby_shirt:forest cargo:olive loafers:brown
rugby_shirt:brown jeans:light sneakers:white
shirt:white knit:burgundy trousers:grey loafers:black
polo:cream trousers:black cap:black
shirt:white sweater_vest:brown trousers:navy loafers:white
tshirt:white cardigan:forest trousers:rust boots:brown
shirt:brown trousers:taupe boots:brown belt:brown
shirt:white blazer:navy trousers:navy loafers:brown tie:navy
shirt:white suede_jacket:brown jeans:black runners:black tie:brown belt:brown
shirt:white blazer:brown jeans:light loafers:brown tie:burgundy
shirt:brown leather_jacket:brown trousers:brown loafers:brown
shirt:cream denim_jacket:dark trousers:cream
rugby_shirt:navy jeans:mid runners:white bag:black
shirt:cream leather_jacket:brown trousers:brown tie:brown
tshirt:white denim_jacket:light jeans:light sneakers:white belt:black
shirt:white jacket:sand baggy_jeans:light sneakers:white tie:black
shirt:white sweater_vest:brown trousers:brown loafers:burgundy tie:brown cap:burgundy
shirt:cream suede_jacket:brown jeans:black boots:sand belt:brown
shirt:white sweater_vest:brown trousers:tan loafers:brown bag:brown
tshirt:white leather_jacket:brown jeans:light sneakers:white
tshirt:white leather_jacket:black trousers:brown belt:brown
knit:brown trousers:sand cap:brown
shirt:sand trousers:olive belt:brown
turtleneck:cream coat:cream trousers:brown loafers:brown belt:brown
tshirt:white suede_jacket:brown trousers:charcoal belt:brown sunglasses:black
= starboy menswear
shirt:white leather_jacket:black baggy_jeans:charcoal sneakers:white tie:black
tshirt:black leather_jacket:black trousers:charcoal boots:black
hoodie:grey leather_jacket:black baggy_jeans:black sneakers:black
hoodie:black baggy_jeans:charcoal sneakers:black
knit:sage baggy_jeans:grey sneakers:black
tshirt:black leather_jacket:black jeans:charcoal sneakers:white belt:black
knit:navy jeans:dark sneakers:white watch:grey
knit:black baggy_jeans:grey sneakers:white watch:grey
half_zip:burgundy shirt:white trousers:black sneakers:burgundy watch:grey
half_zip:black tshirt:white jeans:black boots:black belt:black
shirt:white leather_jacket:brown jeans:mid tie:black bag:black
hoodie:burgundy shirt:white baggy_jeans:grey boots:tan tie:black
turtleneck:black leather_jacket:brown trousers:black boots:black
tank:white jacket:cream trousers:black boots:black belt:black
shirt:white knit:navy cargo:sand belt:brown watch:grey
knit:cream leather_jacket:brown jeans:black sneakers:white watch:black
half_zip:black tshirt:white jeans:mid sneakers:white
shirt:white knit:black trousers:black tie:black
shirt:white suede_jacket:brown jeans:grey tie:black boots:brown
tshirt:white leather_jacket:burgundy trousers:black boots:black belt:black
tshirt:black bomber:black jeans:dark sneakers:black
knit:black suede_jacket:brown jeans:black boots:black
tshirt:black baggy_jeans:charcoal sneakers:black
shirt:black trousers:black boots:black belt:black
shirt:cream leather_jacket:black baggy_jeans:light sneakers:white tie:black
tshirt:grey jacket:black jeans:grey sneakers:forest
tshirt:black trousers:black boots:black belt:black
tshirt:white leather_jacket:brown jeans:light boots:black cap:black
tshirt:white leather_jacket:black jeans:light sneakers:blue
tshirt:black leather_jacket:black trousers:black belt:black
hoodie:black leather_jacket:black jeans:black cap:black
= techwear menswear
hoodie:black jacket:black cargo:black runners:grey
longsleeve:black jacket:charcoal cargo:charcoal boots:black bag:black
windbreaker:black cargo:black sneakers:black cap:black gloves:black
hoodie:black cargo:black boots:black belt:black
tshirt:black cargo:black boots:black
hoodie:cream jacket:olive cargo:brown runners:olive backpack:black
tshirt:black cargo:black sneakers:black watch:black
hoodie:black windbreaker:black cargo:black sneakers:white cap:black
tshirt:white jacket:black cargo:black boots:black
hoodie:black leather_jacket:black cargo:black boots:black
turtleneck:black windbreaker:white cargo:black runners:white
hoodie:grey denim_jacket:black cargo:black runners:grey backpack:black
hoodie:black windbreaker:black cargo:black runners:sand cap:black
hoodie:black joggers:black runners:grey
bomber:black tshirt:black cargo:black boots:black bag:black
tshirt:grey jacket:black cargo:charcoal boots:black
tshirt:black cargo:black runners:black
hoodie:white cargo:black runners:white cap:white
turtleneck:black trench:black cargo:black boots:black
turtleneck:black jacket:black cargo:black boots:black
tshirt:white track_jacket:black cargo:black runners:black
= y2k menswear
layered_tee:black cargo:charcoal sneakers:black
shirt:white leather_jacket:black baggy_jeans:light tie:burgundy sunglasses:brown
tshirt:brown baggy_jeans:charcoal skate_shoes:brown
layered_tee:grey baggy_jeans:black boots:tan cap:navy bag:burgundy
shirt:white leather_jacket:black baggy_jeans:charcoal sneakers:black tie:black
layered_tee:navy baggy_jeans:light sneakers:grey
hoodie:black shirt:white baggy_jeans:charcoal sneakers:black tie:burgundy
hoodie:grey tshirt:black baggy_jeans:black sneakers:grey backpack:black
shirt:white baggy_jeans:charcoal sneakers:black tie:black backpack:black
layered_tee:navy jeans:mid beanie:cream
hoodie:black baggy_jeans:black sneakers:white bag:black
layered_tee:charcoal baggy_jeans:grey sneakers:cream shoulder_bag:brown cap:cream belt:brown
layered_tee:black baggy_jeans:grey cap:charcoal
layered_tee:burgundy baggy_jeans:grey backpack:black cap:charcoal belt:black
track_jacket:navy baggy_jeans:dark sneakers:navy bag:navy
layered_tee:white baggy_jeans:mid sneakers:navy belt:black
sweatshirt:lblue baggy_jeans:light runners:lblue cap:black
hoodie:charcoal tshirt:black baggy_jeans:charcoal skate_shoes:cream belt:black
tshirt:burgundy baggy_jeans:charcoal skate_shoes:black belt:black
hoodie:brown shirt:white baggy_jeans:charcoal tie:black belt:black
layered_tee:blue baggy_jeans:dark belt:black
tshirt:black baggy_jeans:black skate_shoes:black
layered_tee:black baggy_jeans:dark skate_shoes:black
tshirt:sand baggy_jeans:charcoal bag:black
layered_tee:navy baggy_jeans:charcoal cap:sand
layered_tee:forest baggy_jeans:grey bag:black sneakers:white
= elegant menswear
knit_polo:burgundy trousers:black boots:black
turtleneck:black blazer:taupe trousers:navy boots:black
tshirt:black jacket:cream trousers:black loafers:black
shirt:white knit:black trousers:black loafers:black tie:black
shirt:white half_zip:black trousers:black
turtleneck:charcoal blazer:taupe trousers:black boots:black
turtleneck:black blazer:grey trousers:black boots:black
turtleneck:black blazer:charcoal trousers:charcoal sneakers:white
shirt:white blazer:tan trousers:navy loafers:brown belt:brown
shirt:burgundy trousers:black
turtleneck:cream blazer:navy trousers:sand belt:brown
shirt:white trousers:black loafers:black belt:brown
shirt:white half_zip:black trousers:charcoal sneakers:white tie:black
shirt:white blazer:tan trousers:brown
knit_polo:cream trousers:black
shirt:black trousers:charcoal loafers:black belt:black
shirt:white knit:navy trousers:sand
turtleneck:cream coat:cream trousers:brown loafers:brown belt:brown
shirt:navy blazer:taupe trousers:navy loafers:brown belt:brown
shirt:white blazer:black trousers:sand belt:brown
tshirt:white blazer:navy trousers:navy sneakers:white
shirt:burgundy trousers:black loafers:black belt:black
tshirt:white blazer:grey trousers:charcoal boots:black
shirt:white knit:black trousers:charcoal loafers:black tie:charcoal belt:black
shirt:white knit:black trousers:charcoal watch:grey
shirt:white blazer:navy trousers:navy loafers:brown
tshirt:black blazer:brown trousers:brown loafers:black
turtleneck:black blazer:brown trousers:charcoal loafers:black
shirt:black blazer:burgundy trousers:black loafers:black
shirt:white half_zip:brown trousers:black belt:black tie:brown bag:black
knit_polo:black trousers:charcoal
turtleneck:black suede_jacket:brown trousers:black
shirt:navy blazer:navy trousers:cream belt:brown
= coastal womenswear
shirt:lblue linen_pants:white sandals:brown straw_bag:tan
knit:blue linen_pants:cream mules:sand straw_bag:tan
shirt:blue linen_pants:white sandals:brown straw_bag:tan
longsleeve:navy linen_pants:white sandals:brown tote:cream
shirt:blue linen_pants:white sandals:cognac straw_bag:tan
tank:white shirt:lblue linen_pants:white espadrilles:sand straw_bag:tan
shirt:sage tailored_shorts:cream bag:brown headband:navy
shirt:white linen_pants:white straw_bag:tan
tank:navy linen_pants:cream sandals:brown straw_bag:tan
shirt:sand tailored_shorts:sand straw_bag:tan
tank:sand linen_pants:sand sandals:brown straw_bag:tan
shirt:lblue linen_pants:white
tshirt:white shirt:lblue jeans:white runners:grey tote:cream
knit:navy linen_pants:cream sneakers:white straw_bag:tan
shirt:lblue linen_pants:cream sandals:brown straw_bag:tan
camisole:white cardigan:cream linen_pants:sand sandals:brown straw_bag:tan
shirt:lblue skirt:white sandals:white
shirt:lblue linen_pants:cream sandals:brown straw_bag:tan belt:brown
tshirt:white linen_pants:sand sandals:brown straw_bag:tan
shirt:navy linen_pants:white sandals:brown straw_bag:tan
tank:white shirt:lblue linen_pants:cream sandals:brown straw_bag:tan
cable_knit:oat linen_pants:oat sandals:brown tote:cream
shirt:lblue tailored_shorts:white bag:cognac belt:brown
shirt:cream linen_pants:cream sandals:brown straw_bag:tan
cable_knit:cream jeans:white loafers:cognac
shirt:blue skirt:white sandals:cognac straw_bag:tan belt:brown
tank:navy shirt:navy tailored_shorts:white
shirt:lblue jeans:white sneakers:white cap:cream
camisole:white shirt:sage linen_pants:sage sandals:sand straw_bag:tan
tank:navy linen_pants:cream bag:black
tank:tan shirt:blue jeans:white straw_bag:tan
shirt:blue linen_pants:white belt:brown
= tomboy_chic womenswear
tshirt:black blazer:black wide_trousers:black high_tops:black belt:black
tshirt:black wide_trousers:grey loafers:black belt:black
knit:black tshirt:white jeans:mid loafers:black shoulder_bag:brown
vneck_knit:navy shirt:white wide_trousers:black loafers:black tie:black cap:navy
shirt:black pleated_trousers:grey loafers:black belt:black
shirt:white baggy_jeans:grey sneakers:grey tie:burgundy tote:black
tshirt:white blazer:black wide_trousers:charcoal high_tops:black
sweatshirt:brown shirt:white baggy_jeans:charcoal sneakers:black shoulder_bag:brown
knit:burgundy shirt:white wide_trousers:black sneakers:white
track_jacket:black tshirt:white baggy_jeans:charcoal sneakers:white shoulder_bag:olive
tshirt:cream blazer:charcoal jeans:charcoal belt:black
tshirt:grey denim_jacket:mid jeans:mid high_tops:black
shirt:cream coat:charcoal jeans:dark
knit:black shirt:charcoal baggy_jeans:black shoulder_bag:black
vneck_knit:navy shirt:sand wide_trousers:navy loafers:brown
layered_tee:burgundy baggy_jeans:charcoal sneakers:black shoulder_bag:black
turtleneck:black blazer:brown wide_trousers:black bag:black belt:black
tshirt:black leather_jacket:brown wide_trousers:black loafers:black belt:black
hoodie:grey blazer:charcoal wide_trousers:charcoal runners:grey
knit:brown shirt:white pleated_trousers:sand belt:burgundy
knit:black chinos:tan high_tops:black belt:black
turtleneck:burgundy leather_jacket:brown pleated_trousers:brown shoulder_bag:brown
sweater_vest:taupe shirt:black wide_trousers:black sneakers:white belt:black
tshirt:charcoal blazer:taupe baggy_jeans:light loafers:black crossbody:black belt:black
shirt:white track_jacket:forest pleated_trousers:brown loafers:black tie:brown bag:brown
tshirt:white blazer:navy jeans:dark loafers:black shoulder_bag:navy
layered_tee:black long_denim_shorts:black sneakers:black
shirt:cream leather_jacket:brown baggy_jeans:grey loafers:black tie:brown
knit:camel shirt:white pleated_trousers:charcoal sneakers:white belt:cognac
turtleneck:black trench:olive wide_trousers:black crossbody:black
turtleneck:black coat:black jeans:mid
= boho_chic womenswear
knit:cream ruffle_skirt:cream sandals:brown
blouse:sand linen_pants:sand sandals:brown belt:brown bag:brown
lace_cami:cream ruffle_skirt:cream boots:brown kimono:grey wide_belt:brown
lace_cami:cream denim_mini:mid slouch_boots:taupe shoulder_bag:taupe wide_belt:brown
lace_cami:cream kimono:burgundy maxi_skirt:burgundy sneakers:cream shoulder_bag:brown
blouse:cream maxi_skirt:brown shoulder_bag:cream silk_scarf:tan
shirt_dress:brown boots:brown wide_belt:brown shoulder_bag:brown
off_shoulder:cream wide_trousers:rust sandals:brown shoulder_bag:brown
tshirt:charcoal maxi_skirt:cream boots:cognac wide_belt:brown
lace_cami:cream cardigan:cream maxi_skirt:brown sandals:brown shoulder_bag:brown
knit:rust maxi_skirt:rust heeled_boots:cognac crossbody:brown
blouse:cream wide_trousers:rust clutch:cream belt:brown
off_shoulder:cream ruffle_skirt:sand wide_belt:tan clutch:tan
camisole:cream kimono:olive wide_trousers:brown sandals:brown shoulder_bag:brown
blouse:cream suede_fringe:brown ruffle_skirt:cognac boots:cognac shoulder_bag:cream
tank:white kimono:sand ruffle_skirt:sand sandals:brown crossbody:brown belt:brown
turtleneck:cream suede_jacket:brown ruffle_skirt:taupe boots:brown wide_belt:brown
tank:white kimono:rust flared_jeans:mid sandals:brown straw_bag:tan belt:brown
blouse:cream maxi_skirt:brown slouch_boots:brown wide_belt:brown scarf:brown
blouse:white flared_jeans:dark heels:brown shoulder_bag:brown
tank:black maxi_skirt:black sandals:brown straw_bag:tan belt:brown
blouse:cream wide_trousers:olive sandals:brown shoulder_bag:cream belt:brown
camisole:cream cardigan:cream wide_trousers:olive sandals:brown bag:brown
tank:brown wide_trousers:olive platforms:brown shoulder_bag:brown
blouse:cream flared_jeans:mid heels:brown shoulder_bag:brown belt:brown
crop_tee:cream ruffle_skirt:sand sandals:brown straw_bag:tan
blouse:cream wide_trousers:camel belt:brown
knit:cream maxi_skirt:sage belt:brown
lace_cami:cream kimono:rust maxi_skirt:camel sandals:brown straw_bag:tan
= chic womenswear
shirt:white cardigan:navy trousers:cream loafers:brown tote:brown
turtleneck:black jeans:black ballet_flats:brown bag:black
shirt:lblue skirt:cream kitten_heels:lblue bag:cream silk_scarf:lblue belt:brown
vneck_knit:navy shirt:white wide_trousers:cream shoulder_bag:cream belt:brown
knit:black jeans:mid kitten_heels:black shoulder_bag:black silk_scarf:red
turtleneck:cream coat:brown wide_trousers:cream heeled_boots:brown bag:brown
shirt:white trench:sand jeans:white scarf:red bag:brown
turtleneck:black coat:charcoal skirt:black knee_boots:black
turtleneck:black wide_trousers:charcoal boots:black beret:black bag:black belt:black
knit:cream jeans:light shoulder_bag:brown
blouse:white wide_trousers:taupe heels:taupe bag:cream belt:brown
knit_polo:black jeans:white kitten_heels:tan bag:brown belt:brown
shirt:white jeans:light loafers:brown tote:cognac
knit:black trousers:white ballet_flats:white bag:black
turtleneck:navy wide_trousers:tan kitten_heels:navy tote:navy
shirt:white cardigan:red jeans:mid ballet_flats:red bag:burgundy
longsleeve:cream trousers:black heeled_boots:cognac bag:black
shirt:white pleated_trousers:sand tote:sand
turtleneck:cream blazer:brown jeans:dark loafers:brown bag:burgundy silk_scarf:burgundy
cardigan:burgundy trousers:charcoal heels:black bag:black
turtleneck:cream coat:camel mini_skirt:brown tights:brown knee_boots:brown bag:brown
knit:cream pencil_skirt:black knee_boots:black bag:black
tshirt:white cardigan:navy jeans:mid ballet_flats:black bag:black
turtleneck:black mini_skirt:black tights:black
turtleneck:black skirt:cream ballet_flats:black bag:black
turtleneck:burgundy skirt:camel knee_boots:brown bag:brown belt:brown
turtleneck:burgundy wide_trousers:cream heels:black bag:black
turtleneck:rust wide_trousers:grey heels:brown bag:brown belt:brown
dress:black coat:camel tights:black heeled_boots:black shoulder_bag:black
cardigan:navy trousers:cream bag:black silk_scarf:cream belt:black
knit_polo:navy trousers:cream bag:black
knit:cream trousers:brown shoulder_bag:brown belt:brown
= mob_wife womenswear
turtleneck:black fur_coat:brown trousers:black heels:black bag:black
dress:black fur_coat:brown knee_boots:black bag:brown
dress:black fur_coat:brown heels:black bag:brown
turtleneck:black fur_coat:black trousers:black bag:black belt:black
off_shoulder:red pencil_skirt:red heels:black bag:black
camisole:black blazer:black trousers:black belt:black
turtleneck:burgundy coat:burgundy trousers:white bag:burgundy
high_neck_tank:black fur_coat:black trousers:black heeled_boots:brown bag:brown gloves:black
turtleneck:black leather_jacket:black trousers:black heels:black bag:black
dress:black coat:black knee_boots:black gloves:black
turtleneck:black fur_coat:brown trousers:navy heels:burgundy bag:black gloves:black
dress:black fur_coat:cream heels:black bag:black gloves:black
dress:black fur_coat:cream heels:black
dress:red fur_coat:black heels:black
mini_dress:burgundy fur_coat:brown tights:black heels:burgundy bag:burgundy
mini_dress:black blazer:black tights:black heels:black gloves:black
dress:black fur_coat:brown heels:black bag:black gloves:black
dress:burgundy fur_coat:cream gloves:burgundy
turtleneck:black fur_coat:cream mini_skirt:black knee_boots:black bag:black gloves:black
turtleneck:black leather_jacket:black pencil_skirt:black knee_boots:black shoulder_bag:black gloves:black
mini_dress:black fur_coat:sand tights:black heels:black bag:black gloves:black
turtleneck:black fur_coat:brown jeans:dark heels:black
slip_dress:brown fur_coat:cream heels:brown
shirt:cream fur_coat:black trousers:cream belt:black
turtleneck:black blazer:black trousers:black sunglasses:black
= frugal_chic womenswear
tshirt:white blazer:sand trousers:black ballet_flats:black
knit:brown shirt:white pleated_trousers:sand shoulder_bag:brown belt:brown
knit:taupe trousers:cream boots:cream shoulder_bag:brown belt:brown
shirt:white jeans:mid loafers:brown tote:cognac belt:black
shirt:blue trousers:cream sandals:brown shoulder_bag:black belt:black
blouse:white jeans:mid heeled_boots:brown
shirt:cream wide_trousers:lblue shoulder_bag:brown belt:brown
turtleneck:charcoal coat:charcoal jeans:dark heeled_boots:black bag:black
tshirt:white cardigan:sand trousers:sand sneakers:white bag:cream
cardigan:navy jeans:mid ballet_flats:black bag:black silk_scarf:navy
turtleneck:black trousers:cream bag:burgundy belt:black
knit:taupe wide_trousers:brown sneakers:grey crossbody:taupe
sweater_vest:taupe shirt:white jeans:mid sneakers:white bag:taupe
longsleeve:cream blazer:black jeans:charcoal loafers:burgundy tote:black silk_scarf:burgundy
tshirt:white blazer:sand trousers:black straw_bag:tan belt:brown
tshirt:white cardigan:taupe jeans:grey sneakers:taupe tote:taupe
cardigan:brown tshirt:white jeans:mid boots:brown shoulder_bag:brown
knit:taupe shirt:white pleated_skirt:brown boots:brown
shirt:white jeans:mid loafers:sand tote:brown
knit:black shirt:olive trousers:black boots:black
tshirt:black blazer:grey trousers:black sneakers:white bag:black
sweater_vest:charcoal tshirt:white trousers:charcoal boots:black silk_scarf:tan
shirt:sand trousers:brown sneakers:taupe bag:black
shirt:blue skirt:navy heels:black bag:black belt:black
knit:burgundy wide_trousers:brown heels:brown shoulder_bag:taupe
knit:oat jeans:dark loafers:brown crossbody:burgundy belt:brown
shirt:white jeans:light loafers:brown bag:brown
tshirt:white trousers:sand crossbody:brown belt:brown
shirt:lblue tshirt:cream trousers:cream shoulder_bag:burgundy
= romantic womenswear
camisole:cream cardigan:blush skirt:cream ballet_flats:blush bag:cream
cardigan:burgundy skirt:cream heeled_boots:cognac bag:cream
off_shoulder:white cardigan:cream flared_jeans:mid
blouse:cream ruffle_skirt:blush heels:sand bag:cream
blouse:blush maxi_skirt:brown heels:brown bag:brown belt:brown
lace_cami:cream cardigan:sage trousers:taupe shoulder_bag:brown belt:brown
knit:cream maxi_skirt:blush kitten_heels:cream bag:cream
blouse:cream jeans:mid bag:brown belt:brown
lace_cami:cream cardigan:sand trousers:taupe
blouse:white skirt:blush bag:cream
ruffle_blouse:white skirt:forest boots:black belt:black
blouse:cream skirt:blush heels:cream
knit:white maxi_skirt:blush ballet_flats:cream shoulder_bag:cream
cardigan:cream maxi_skirt:blush ballet_flats:cream bag:cream
camisole:white cardigan:blush skirt:cream heels:cream bag:tan
blouse:white mini_skirt:cream ballet_flats:blush bag:blush
peplum_top:white ruffle_mini:blush straw_bag:tan
blouse:cream jeans:dark loafers:brown bag:brown belt:brown
cardigan:blush dress:cream ballet_flats:blush
knit:forest shirt:white skirt:rust boots:brown bag:brown
cardigan:blush lace_cami:cream skirt:cream knee_boots:brown
ruffle_blouse:white jeans:dark ballet_flats:black bag:brown belt:brown
ruffle_blouse:blush wide_trousers:cream heels:blush belt:tan
blouse:white slip_dress:cream heels:blush
knit:cream wide_trousers:brown sneakers:white shoulder_bag:brown belt:brown
blouse:blush wide_trousers:white ballet_flats:tan bag:tan
ruffle_blouse:cream wide_trousers:cream heels:tan bag:cream
dress:butter heels:brown bag:brown
dress:blush heels:brown straw_bag:tan
ruffle_dress:blush heels:tan bag:cream
blouse:white jeans:mid heels:blush
= dark_academia womenswear
turtleneck:forest trousers:brown boots:brown eyeglasses:brown
turtleneck:black cardigan:brown skirt:brown boots:brown shoulder_bag:brown
shirt:gold blazer:charcoal wide_trousers:black boots:black belt:black
turtleneck:brown mini_skirt:brown tights:brown knee_boots:brown shoulder_bag:brown
sweater_vest:brown shirt:lblue wide_trousers:brown boots:brown tie:brown belt:brown
turtleneck:black blazer:brown wide_trousers:black bag:black belt:black
turtleneck:black coat:brown trousers:olive scarf:forest belt:brown
knit:brown shirt:white coat:brown skirt:brown shoulder_bag:brown
vneck_knit:brown shirt:white coat:brown wide_trousers:brown loafers:black bag:brown
sweater_vest:charcoal shirt:black coat:black skirt:brown boots:black tie:black beret:black
turtleneck:tan mini_skirt:brown tights:brown boots:white
turtleneck:black mini_skirt:burgundy tights:black knee_boots:black
blouse:cream waistcoat:brown mini_skirt:brown tights:brown loafers:brown
shirt:cream coat:brown skirt:brown boots:brown bag:brown belt:brown
turtleneck:black skirt:brown boots:brown
shirt:white coat:black wide_trousers:black loafers:black tie:burgundy bag:black
sweater_vest:forest shirt:lblue jeans:dark bag:brown belt:brown
blouse:cream maxi_skirt:brown boots:brown bag:brown belt:brown
shirt:white coat:brown wide_trousers:brown tie:brown bag:burgundy
knit:brown shirt:white wide_trousers:black loafers:black shoulder_bag:black
knit:burgundy wide_trousers:brown loafers:brown shoulder_bag:brown belt:brown
turtleneck:black cardigan:charcoal maxi_skirt:charcoal heeled_boots:black shoulder_bag:black
turtleneck:brown trousers:brown boots:brown
sweater_vest:brown shirt:white blazer:brown skirt:brown knee_boots:brown
turtleneck:black coat:brown wide_trousers:brown scarf:burgundy
half_zip:sage wide_trousers:brown belt:brown shoulder_bag:brown
shirt:burgundy wide_trousers:black heels:burgundy shoulder_bag:burgundy
shirt:cream trousers:brown loafers:brown
shirt:white waistcoat:charcoal blazer:charcoal trousers:black tie:burgundy
turtleneck:burgundy blazer:brown maxi_skirt:brown heels:burgundy bag:burgundy belt:brown
knit:brown shirt:white pleated_trousers:sand shoulder_bag:brown belt:brown
turtleneck:sage skirt:black boots:black shoulder_bag:black
waistcoat:black blouse:cream pleated_skirt:black tights:black shoulder_bag:black
"""


def _read(text: str) -> dict[str, dict[str, list[Worn]]]:
    seen: dict[str, dict[str, list[Worn]]] = {}
    rows: list[Worn] = []
    section = ""
    for line in text.strip().splitlines():
        if line.startswith("="):
            _, style, section = line.split()
            rows = seen.setdefault(style, {}).setdefault(section, [])
        else:
            rows.append(tuple((t, c) for t, _, c in (p.partition(":") for p in line.split()) if not (section == "menswear" and t in BAGS)))
    return seen


SEEN = _read(_SEEN)

assert all(t in GARMENTS and c for by in SEEN.values() for rows in by.values() for look in rows for t, c in look)
