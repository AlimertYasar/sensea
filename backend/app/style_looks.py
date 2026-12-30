"""Whole outfits people wear in a style, as garment types: what the stylist is shown before it builds its own.

Collected in December 2026 from about 1,200 outfits seen while researching the styles; no picture, person or brand is
kept, only which pieces go together. A few are drawn at random for every request, so the same words on another
day start from other outfits. When none of them suits the day, a style offers a random handful of its own pieces (fallback.WARDROBE).
"""

from __future__ import annotations

import random

from . import taste
from .catalog import BAGS, GARMENTS, MENSWEAR_BLOCK, drawn

SHOWN = 4  # looks in one request

# style: {section: "season: types; season: types"}   season: hot / mild / cold
_LOOKS: dict[str, dict[str, str]] = {
    "sporty": {
        "menswear": """
            hot: tshirt shorts runners; hot: tank shorts sneakers sunglasses; hot: oversize_tee shorts runners cap
            mild: tshirt wide_joggers track_jacket runners; mild: sweatshirt shorts sneakers cap; mild: half_zip joggers runners watch
            mild: hoodie wide_joggers runners cap; mild: zip_hoodie joggers chunky_sneakers backpack
            cold: sweatshirt joggers gilet chunky_sneakers; cold: half_zip wide_joggers puffer runners beanie; cold: hoodie joggers parka high_tops
            hot: tshirt athletic_shorts runners cap; hot: tank athletic_shorts runners duffel
            mild: sweatshirt jersey_shorts court_sneakers cap; mild: tshirt joggers windbreaker runners duffel""",
        "womenswear": """
            hot: oversize_tee leggings runners cap; hot: crop_tee shorts sneakers sunglasses; hot: tank leggings runners backpack
            mild: hoodie leggings runners cap crossbody; mild: sweatshirt leggings runners cap; mild: zip_hoodie wide_joggers runners shoulder_bag
            mild: half_zip wide_joggers sneakers; mild: crop_tee wide_joggers track_jacket runners; mild: longsleeve leggings gilet runners
            cold: longsleeve leggings puffer runners; cold: hoodie wide_joggers long_puffer chunky_sneakers beanie; cold: half_zip leggings gilet runners headband
            mild: zip_training_top leggings runners cap
            mild: zip_training_top wide_joggers court_sneakers duffel; mild: crop_tee wide_joggers windbreaker court_sneakers
            cold: sweatshirt leggings puffer platform_shearling beanie; mild: hoodie wide_joggers shearling_slippers""",
    },
    "old_money": {
        "menswear": """
            hot: polo linen_pants loafers; hot: linen_shirt linen_pants loafers belt; hot: polo tailored_shorts loafers sunglasses; hot: shirt tailored_shorts loafers watch
            mild: knit pleated_trousers loafers belt; mild: vneck_knit pleated_trousers loafers tie watch; mild: cable_knit trousers loafers
            mild: sweater_vest pleated_trousers oxfords tie; mild: half_zip trousers loafers sunglasses; mild: shirt chinos db_blazer loafers belt
            cold: turtleneck pleated_trousers coat loafers watch; cold: half_zip trousers peacoat chelsea; cold: cable_knit pleated_trousers trench boots scarf
            mild: knit_polo pleated_trousers loafers belt
            mild: shirt chinos suede_jacket loafers
            hot: striped_polo linen_pants loafers sunglasses; mild: rugby_shirt chinos loafers belt
            mild: half_zip wide_pleated suede_loafers steel_watch; mild: sweater_vest wide_pleated loafers steel_watch tinted_glasses
            mild: tshirt wide_pleated shawl_cardigan bit_loafers watch; mild: shirt trousers db_blazer bit_loafers tie; mild: polo trousers leather_jacket loafers sunglasses
            cold: half_zip wide_pleated coat bit_loafers steel_watch; hot: polo wide_pleated suede_loafers tinted_glasses""",
        "womenswear": """
            hot: waistcoat pleated_skirt kitten_heels bag; hot: linen_shirt maxi_skirt sandals belt; hot: off_shoulder skirt sandals tote; hot: polo linen_pants loafers sunglasses
            mild: knit wide_trousers ballet_flats belt; mild: shirt wide_trousers cardigan kitten_heels bag; mild: sweater_vest pleated_trousers loafers belt
            mild: shirt wide_trousers kitten_heels sunglasses; mild: polo wide_trousers ballet_flats bag; mild: knit_dress trench loafers belt
            cold: turtleneck mini_skirt coat knee_boots tights; cold: turtleneck flared_jeans coat boots scarf; cold: cable_knit pleated_skirt coat knee_boots bag
            hot: linen_shirt skirt sandals belt straw_bag; hot: high_neck_tank linen_pants sandals straw_bag
            mild: knit_polo wide_trousers ballet_flats bag
            cold: turtleneck flared_jeans coat heeled_boots scarf
            mild: half_zip wide_pleated suede_loafers steel_watch; mild: shirt wide_pleated shawl_cardigan bit_loafers belt""",
    },
    "classic": {
        "menswear": """
            hot: linen_shirt pleated_trousers loafers belt; hot: polo trousers loafers watch
            mild: shirt trousers blazer oxfords tie bag; mild: shirt trousers db_blazer loafers tie; mild: knit pleated_trousers db_blazer loafers eyeglasses
            mild: turtleneck trousers blazer chelsea watch; mild: vneck_knit pleated_trousers loafers tie; mild: waistcoat pleated_trousers oxfords watch
            cold: turtleneck trousers coat oxfords bag; cold: shirt pleated_trousers trench chelsea scarf; cold: knit trousers peacoat boots gloves
            mild: knit_polo pleated_trousers loafers watch
            mild: shirt trousers overshirt chelsea
            mild: sweater_vest wide_pleated bit_loafers tinted_glasses; mild: shirt wide_pleated shawl_cardigan loafers steel_watch""",
        "womenswear": """
            hot: waistcoat wide_trousers kitten_heels bag; hot: blouse linen_pants loafers belt; hot: camisole wide_trousers sandals clutch
            mild: turtleneck wide_trousers blazer heels bag; mild: shirt trousers blazer loafers clutch; mild: turtleneck trousers blazer boots
            mild: blouse wide_trousers tweed_jacket kitten_heels bag; mild: waistcoat wide_trousers loafers belt; mild: blouse pencil_skirt blazer heels
            cold: turtleneck wide_trousers coat boots earrings; cold: turtleneck pencil_skirt coat knee_boots bag; cold: knit trousers trench chelsea scarf
            hot: high_neck_tank wide_trousers kitten_heels bag
            mild: turtleneck trousers blazer heeled_boots bag
            cold: turtleneck wide_trousers coat heeled_boots earrings""",
    },
    "minimal": {
        "menswear": """
            hot: tshirt trousers sneakers; hot: tshirt pleated_trousers sneakers belt; hot: linen_shirt linen_pants loafers
            mild: tshirt jeans jacket sneakers watch; mild: half_zip wide_trousers sneakers; mild: shirt wide_trousers sneakers; mild: henley wide_trousers sneakers tote
            mild: polo jeans oxfords sunglasses; mild: knit trousers loafers; mild: sweatshirt pleated_trousers sneakers eyeglasses
            cold: knit jeans leather_jacket sneakers; cold: turtleneck wide_trousers coat chelsea; cold: half_zip trousers long_puffer boots
            mild: tshirt jeans overshirt court_sneakers
            mild: knit_polo wide_trousers loafers; mild: tshirt pleated_trousers suede_jacket court_sneakers
            mild: tshirt wide_pleated shawl_cardigan suede_loafers; mild: knit wide_pleated belt loafers steel_watch; hot: tshirt wide_pleated suede_loafers steel_watch""",
        "womenswear": """
            hot: tshirt pleated_trousers loafers; hot: tank jeans sandals belt; hot: linen_shirt linen_pants sandals belt; hot: tank wide_trousers sandals bag
            mild: half_zip trousers sneakers shoulder_bag; mild: tshirt jeans cardigan sneakers tote; mild: tshirt jeans blazer loafers tote
            mild: henley wide_trousers sneakers bag; mild: bodysuit trousers ballet_flats belt; mild: slip_dress blazer mules
            cold: turtleneck wide_trousers coat boots; cold: knit maxi_skirt coat chelsea bag; cold: sweater_vest trousers trench loafers scarf
            hot: high_neck_tank wide_trousers sandals belt
            mild: shirt jeans court_sneakers tote
            cold: turtleneck jeans coat heeled_boots""",
    },
    "streetwear": {
        "menswear": """
            hot: oversize_tee baggy_jeans sneakers cap; hot: jersey long_denim_shorts high_tops cap; hot: tank cargo chunky_sneakers sunglasses
            mild: hoodie baggy_jeans high_tops cap; mild: oversize_tee cargo sneakers beanie; mild: hoodie baggy_jeans denim_jacket work_boots cap
            mild: tshirt baggy_jeans work_jacket runners cap; mild: half_zip baggy_jeans sneakers cap; mild: zip_hoodie baggy_jeans work_boots belt
            mild: camp_shirt baggy_jeans work_boots cap; mild: tshirt baggy_jeans track_jacket sneakers tote
            cold: hoodie cargo puffer work_boots beanie; cold: sweatshirt baggy_jeans parka chunky_sneakers beanie; cold: hoodie baggy_jeans varsity high_tops backpack
            hot: oversize_tee jersey_shorts court_sneakers cap
            mild: hoodie jersey_shorts clogs cap; mild: tshirt cargo windbreaker sneakers cap
            mild: layered_tee baggy_jeans skate_shoes beanie; mild: flannel_shirt baggy_jeans skate_shoes cap; hot: oversize_tee long_denim_shorts skate_shoes cap
            cold: hoodie baggy_jeans puffer shearling_boots beanie; mild: hoodie baggy_jeans shearling_slippers cap""",
        "womenswear": """
            hot: crop_tee baggy_jeans sneakers cap; hot: jersey baggy_jeans sneakers shoulder_bag; hot: lace_cami cargo mules shoulder_bag; hot: tank long_denim_shorts high_tops cap
            mild: tank baggy_jeans leather_jacket sneakers; mild: crop_tee cargo leather_jacket chunky_sneakers sunglasses; mild: shirt baggy_jeans sneakers tie tote
            mild: hoodie baggy_jeans boots beanie; mild: tshirt baggy_jeans varsity sneakers shoulder_bag; mild: tshirt denim_skirt track_jacket sneakers
            mild: tank cargo bomber sneakers cap
            cold: hoodie baggy_jeans puffer work_boots beanie; cold: turtleneck cargo leather_jacket boots shoulder_bag; cold: sweatshirt wide_joggers parka chunky_sneakers beanie
            hot: crop_tee denim_mini sneakers shoulder_bag
            mild: tshirt denim_mini track_jacket court_sneakers; mild: tank baggy_jeans windbreaker court_sneakers cap
            cold: hoodie wide_joggers puffer platform_shearling shoulder_bag; mild: hoodie baggy_jeans shearling_slippers cap""",
    },
    "casual": {
        "menswear": """
            hot: oversize_tee long_denim_shorts sneakers cap; hot: camp_shirt shorts runners cap; hot: tshirt shorts sneakers cap; hot: linen_shirt linen_pants espadrilles
            mild: polo cargo sneakers watch; mild: linen_shirt baggy_jeans sneakers; mild: half_zip trousers sneakers cap; mild: half_zip jeans sneakers
            mild: denim_shirt chinos boots belt; mild: tshirt slim_jeans leather_jacket sneakers; mild: shirt jeans work_jacket boots
            cold: hoodie trousers gilet runners; cold: knit jeans parka boots beanie; cold: sweatshirt jeans peacoat chelsea scarf
            hot: tshirt jersey_shorts court_sneakers cap
            mild: tshirt jeans suede_jacket court_sneakers; mild: tshirt chinos overshirt boots; mild: knit_polo jeans clogs
            mild: layered_tee jeans sneakers cap; mild: rugby_shirt chinos sneakers
            cold: flannel_shirt jeans parka boots beanie; hot: striped_polo shorts sneakers sunglasses
            cold: hoodie jeans parka shearling_boots beanie; mild: sweatshirt jeans shearling_slippers
            mild: hoodie baggy_jeans denim_jacket moccasins sunglasses; mild: longsleeve baggy_jeans leather_jacket sneakers cap; cold: henley jeans puffer boots belt""",
        "womenswear": """
            hot: camisole tailored_shorts sneakers belt; hot: tshirt denim_skirt sneakers bag; hot: camisole ruffle_skirt sneakers; hot: tank denim_shorts sandals tote
            hot: maxi_dress sandals tote
            mild: half_zip baggy_jeans sneakers belt; mild: tshirt jeans leather_jacket ballet_flats shoulder_bag; mild: tank jeans cardigan sneakers
            mild: knit jeans loafers belt; mild: sweatshirt leggings sneakers tote; mild: polo wide_trousers sneakers cap; mild: shirt_dress denim_jacket sneakers
            cold: cable_knit jeans coat boots scarf; cold: turtleneck baggy_jeans parka boots beanie; cold: sweatshirt jeans long_puffer sneakers beanie
            hot: camisole ruffle_mini court_sneakers; hot: tshirt wrap_skort sneakers bag; hot: tank denim_mini sandals straw_bag
            mild: half_zip baggy_jeans court_sneakers belt; mild: tshirt jeans suede_jacket ballet_flats shoulder_bag; mild: polo denim_mini court_sneakers
            cold: sweatshirt leggings long_puffer lined_boots beanie; cold: knit jeans coat lined_boots scarf
            cold: cable_knit leggings coat shearling_boots scarf; cold: hoodie leggings long_puffer platform_shearling; mild: sweatshirt jeans shearling_slippers tote""",
    },
    "clean": {
        "menswear": """
            hot: tshirt pleated_trousers loafers belt; hot: polo pleated_trousers sneakers watch; hot: polo chinos loafers
            hot: linen_shirt linen_pants sneakers; hot: oversize_tee tailored_shorts sneakers sunglasses
            mild: henley wide_trousers sneakers eyeglasses; mild: knit_polo pleated_trousers sneakers; mild: tshirt wide_trousers jacket runners crossbody
            mild: tshirt jeans jacket sneakers watch; mild: half_zip baggy_jeans sneakers cap; mild: knit chinos sneakers watch
            mild: vneck_knit pleated_trousers loafers belt; mild: half_zip pleated_trousers sneakers
            cold: knit baggy_jeans leather_jacket sneakers watch; cold: knit pleated_trousers coat loafers belt; cold: half_zip wide_trousers coat sneakers
            mild: knit wide_pleated suede_loafers steel_watch; hot: tshirt wide_pleated suede_loafers belt""",
        "womenswear": """
            hot: tshirt baggy_jeans court_sneakers shoulder_bag earrings; hot: camisole wide_joggers court_sneakers earrings; hot: tank jeans sandals tote
            hot: camisole denim_mini court_sneakers bracelet; hot: tshirt ruffle_mini court_sneakers necklace; hot: tank linen_pants sneakers tote
            hot: tank denim_shorts court_sneakers tote sunglasses; hot: crop_tee baggy_jeans sneakers shoulder_bag
            mild: tshirt baggy_jeans leather_jacket runners shoulder_bag; mild: longsleeve wide_joggers sneakers shoulder_bag
            mild: camisole jeans cardigan runners shoulder_bag; mild: camisole wide_joggers cardigan court_sneakers; mild: off_shoulder jeans court_sneakers earrings
            mild: off_shoulder wide_trousers loafers tote; mild: tshirt wide_trousers sneakers earrings; mild: cable_knit jeans court_sneakers
            cold: cable_knit baggy_jeans coat court_sneakers shoulder_bag; cold: knit jeans trench boots scarf; cold: half_zip baggy_jeans puffer boots scarf
            cold: half_zip leggings puffer lined_boots; cold: knit wide_joggers puffer lined_boots shoulder_bag
            cold: knit leggings coat platform_shearling scarf; cold: half_zip wide_joggers puffer shearling_boots; mild: longsleeve wide_joggers shearling_slippers shoulder_bag""",
    },
    "stockholm": {
        "menswear": """
            hot: tshirt jeans sneakers sunglasses; hot: linen_shirt tailored_shorts court_sneakers; hot: shirt linen_pants loafers sunglasses
            hot: polo shorts clogs sunglasses; hot: tshirt shorts court_sneakers belt; hot: tshirt jeans clogs; hot: linen_shirt shorts sandals cap watch
            hot: polo linen_pants sneakers sunglasses
            mild: cable_knit jeans sneakers cap; mild: shirt jeans jacket sneakers; mild: tshirt jeans overshirt sneakers; mild: half_zip jeans runners watch
            mild: knit jeans court_sneakers watch; mild: knit_polo pleated_trousers sneakers; mild: hoodie slim_jeans sneakers belt
            mild: knit chinos sneakers watch; mild: tshirt jeans gilet clogs
            cold: knit baggy_jeans coat loafers scarf; cold: hoodie slim_jeans gilet sneakers bag; cold: knit jeans work_jacket sneakers scarf cap
            cold: half_zip jeans coat chelsea scarf
            hot: striped_polo linen_pants loafers; mild: rugby_shirt jeans sneakers cap; mild: layered_tee jeans court_sneakers
            cold: cable_knit jeans puffer shearling_boots beanie; mild: half_zip jeans shearling_slippers
            mild: tshirt wide_pleated shawl_cardigan moccasins; mild: hoodie baggy_jeans jacket moccasins tinted_glasses""",
        "womenswear": """
            hot: tshirt denim_shorts clogs shoulder_bag; hot: tshirt ruffle_mini sneakers; hot: ruffle_blouse denim_mini ballet_flats tote
            hot: linen_shirt jeans sandals shoulder_bag
            mild: longsleeve jeans court_sneakers scarf; mild: sweatshirt jeans sneakers shoulder_bag; mild: vneck_knit flared_jeans court_sneakers tote
            mild: knit flared_jeans sneakers necklace; mild: knit jeans trench court_sneakers scarf; mild: tshirt jeans peacoat court_sneakers tote
            mild: tshirt baggy_jeans cardigan clogs shoulder_bag
            cold: hoodie flared_jeans puffer boots scarf; cold: knit denim_mini coat slouch_boots shoulder_bag; cold: off_shoulder baggy_jeans coat boots shoulder_bag
            cold: turtleneck jeans coat heeled_boots bag; cold: half_zip baggy_jeans puffer boots shoulder_bag scarf
            cold: knit jeans coat lined_boots scarf; cold: hoodie jeans puffer lined_boots shoulder_bag
            cold: knit jeans coat shearling_boots scarf; cold: turtleneck jeans puffer platform_shearling; mild: knit jeans shearling_slippers tote""",
    },
    "downtown": {
        "menswear": """
            hot: tshirt long_denim_shorts high_tops backpack; hot: camp_shirt long_denim_shorts court_sneakers ring
            hot: camp_shirt baggy_jeans high_tops messenger_bag; hot: oversize_tee wide_trousers high_tops backpack
            mild: tshirt baggy_jeans high_tops messenger_bag; mild: oversize_tee baggy_jeans court_sneakers ring; mild: sweatshirt jeans high_tops
            mild: shirt baggy_jeans leather_jacket boots tie; mild: hoodie baggy_jeans leather_jacket sneakers cap; mild: tshirt baggy_jeans leather_jacket boots
            mild: tshirt baggy_jeans suede_jacket court_sneakers
            cold: knit baggy_jeans leather_jacket runners; cold: henley jeans leather_jacket boots sunglasses; cold: shirt baggy_jeans leather_jacket boots tie
            cold: hoodie wide_trousers leather_jacket boots beanie; cold: hoodie baggy_jeans puffer high_tops beanie; cold: turtleneck baggy_jeans coat boots scarf
            cold: knit wide_trousers coat boots; cold: henley baggy_jeans coat work_boots
            mild: layered_tee baggy_jeans skate_shoes backpack; mild: flannel_shirt baggy_jeans high_tops ring; hot: tshirt long_denim_shorts skate_shoes""",
        "womenswear": """
            hot: tshirt denim_shorts high_tops shoulder_bag; hot: henley denim_shorts sneakers belt; hot: lace_cami baggy_jeans high_tops necklace
            hot: ruffle_blouse denim_shorts high_tops tote; hot: blouse denim_mini high_tops tote necklace; hot: camisole denim_mini court_sneakers shoulder_bag
            hot: tshirt denim_mini court_sneakers shoulder_bag; hot: blouse denim_mini slouch_boots shoulder_bag wide_belt
            mild: henley flared_jeans boots shoulder_bag; mild: henley baggy_jeans high_tops necklace; mild: longsleeve baggy_jeans sneakers belt
            mild: tshirt jeans leather_jacket boots backpack; mild: tank baggy_jeans leather_jacket boots shoulder_bag
            mild: blouse flared_jeans leather_jacket ballet_flats shoulder_bag; mild: tank baggy_jeans suede_jacket boots shoulder_bag
            cold: knit denim_mini coat knee_boots tights shoulder_bag; cold: off_shoulder jeans leather_jacket boots necklace
            cold: zip_hoodie baggy_jeans leather_jacket boots shoulder_bag; cold: cable_knit flared_jeans coat boots shoulder_bag; cold: turtleneck baggy_jeans coat boots belt""",
    },
    "vintage": {
        "menswear": """
            hot: camp_shirt pleated_trousers loafers watch; hot: polo pleated_trousers loafers belt; hot: camp_shirt jeans high_tops; hot: tshirt jeans boots belt
            hot: camp_shirt shorts court_sneakers
            hot: knit_polo pleated_trousers sneakers belt; hot: linen_shirt linen_pants loafers bag; hot: camp_shirt long_denim_shorts court_sneakers crossbody
            hot: henley cargo loafers cap belt; hot: polo tailored_shorts loafers cap
            mild: shirt pleated_trousers loafers belt; mild: sweater_vest pleated_trousers loafers tie; mild: sweater_vest pleated_trousers oxfords tie belt
            mild: tshirt jeans work_jacket sneakers; mild: tshirt trousers denim_jacket boots; mild: shirt baggy_jeans high_tops tie; mild: shirt jeans work_boots cap
            mild: knit_polo pleated_trousers loafers belt; mild: tshirt jeans suede_jacket court_sneakers
            cold: shirt flared_jeans blazer loafers tie; cold: shirt baggy_jeans leather_jacket boots belt; cold: knit pleated_trousers peacoat boots scarf
            cold: turtleneck pleated_trousers peacoat boots cap; cold: sweater_vest pleated_trousers coat oxfords tie; cold: shirt jeans coat work_boots scarf
            hot: striped_polo pleated_trousers loafers belt; mild: rugby_shirt jeans court_sneakers cap; mild: flannel_shirt jeans work_boots belt
            cold: flannel_shirt jeans coat work_boots scarf
            mild: sweater_vest wide_pleated bit_loafers tinted_glasses; mild: tshirt jeans denim_jacket moccasins""",
    },
    "starboy": {
        "menswear": """
            hot: tshirt jeans sneakers sunglasses; hot: tshirt baggy_jeans loafers belt eyeglasses; hot: tshirt wide_trousers loafers belt
            hot: polo linen_pants sneakers cap; hot: polo athletic_shorts sneakers watch; hot: oversize_tee athletic_shorts sneakers sunglasses
            mild: knit baggy_jeans sneakers bracelet; mild: half_zip jeans loafers watch; mild: tshirt jeans leather_jacket sneakers belt
            mild: hoodie baggy_jeans leather_jacket court_sneakers cap; mild: shirt baggy_jeans leather_jacket sneakers tie
            cold: turtleneck trousers leather_jacket loafers belt; cold: hoodie baggy_jeans leather_jacket court_sneakers cap
            cold: knit jeans coat loafers belt; cold: hoodie cargo puffer work_boots beanie
            cold: turtleneck baggy_jeans coat loafers ring; cold: zip_hoodie baggy_jeans puffer high_tops
            mild: tshirt wide_pleated leather_jacket bit_loafers steel_watch""",
    },
    "techwear": {
        "menswear": """
            hot: tshirt cargo sneakers watch; hot: oversize_tee cargo runners cap; hot: tshirt shorts runners crossbody
            hot: oversize_tee shorts court_sneakers; hot: tshirt shorts work_boots cap; hot: camp_shirt shorts runners crossbody; hot: tshirt shorts high_tops
            mild: oversize_tee cargo work_boots; mild: hoodie cargo runners cap; mild: hoodie cargo chunky_sneakers gloves; mild: tshirt cargo jacket high_tops
            mild: tshirt joggers windbreaker sneakers; mild: hoodie cargo windbreaker runners cap; mild: zip_hoodie cargo gilet work_boots
            cold: hoodie joggers windbreaker runners backpack; cold: turtleneck cargo raincoat work_boots; cold: tshirt cargo parka chunky_sneakers
            cold: hoodie cargo parka work_boots beanie""",
    },
    "y2k": {
        "menswear": """
            hot: oversize_tee baggy_jeans chunky_sneakers bracelet; hot: camp_shirt baggy_jeans high_tops bracelet; hot: jersey long_denim_shorts chunky_sneakers cap
            hot: oversize_tee long_denim_shorts court_sneakers watch; hot: jersey long_denim_shorts runners sunglasses belt
            hot: tank athletic_shorts slides cap; hot: tshirt long_denim_shorts high_tops bracelet; hot: camp_shirt long_denim_shorts loafers
            mild: oversize_tee baggy_jeans chunky_sneakers ring; mild: oversize_tee baggy_jeans high_tops cap; mild: longsleeve baggy_jeans court_sneakers belt
            mild: tshirt baggy_jeans sneakers beanie; mild: polo baggy_jeans sneakers ring; mild: sweatshirt baggy_jeans runners cap
            mild: waistcoat baggy_jeans high_tops tie; mild: zip_hoodie baggy_jeans chunky_sneakers belt; mild: tshirt baggy_jeans track_jacket chunky_sneakers
            cold: tshirt baggy_jeans leather_jacket chunky_sneakers cap; cold: shirt baggy_jeans leather_jacket sneakers tie
            cold: henley jeans leather_jacket boots sunglasses; cold: zip_hoodie baggy_jeans puffer chunky_sneakers beanie
            cold: longsleeve baggy_jeans puffer court_sneakers cap; cold: sweatshirt wide_joggers puffer runners beanie
            hot: jersey long_denim_shorts skate_shoes cap; hot: oversize_tee long_denim_shorts skate_shoes; mild: layered_tee baggy_jeans skate_shoes beanie
            mild: zip_hoodie baggy_jeans skate_shoes cap; cold: layered_tee baggy_jeans puffer skate_shoes beanie
            cold: zip_hoodie baggy_jeans puffer shearling_boots beanie""",
    },
    "elegant": {
        "menswear": """
            hot: shirt pleated_trousers loafers belt watch; hot: polo linen_pants loafers watch; hot: tshirt pleated_trousers loafers belt
            mild: shirt pleated_trousers leather_jacket oxfords belt; mild: knit_polo pleated_trousers loafers belt; mild: vneck_knit pleated_trousers loafers tie belt
            mild: knit pleated_trousers loafers watch; mild: half_zip pleated_trousers loafers tie; mild: waistcoat trousers oxfords watch
            mild: shirt pleated_trousers db_blazer loafers tie; mild: knit_polo wide_trousers sneakers belt
            hot: polo pleated_trousers sneakers watch
            cold: turtleneck pleated_trousers coat loafers belt
            hot: knit_polo pleated_trousers loafers watch; hot: linen_shirt pleated_trousers sneakers watch; hot: shirt linen_pants sneakers sunglasses
            cold: turtleneck pleated_trousers coat chelsea belt; cold: turtleneck trousers coat oxfords bag; cold: shirt trousers coat oxfords tie
            cold: shirt pleated_trousers leather_jacket loafers tie; cold: half_zip trousers suede_jacket loafers belt; cold: turtleneck trousers coat chelsea belt
            hot: striped_polo pleated_trousers loafers belt; hot: striped_polo linen_pants loafers sunglasses
            mild: tshirt wide_pleated belt bit_loafers steel_watch; mild: tshirt wide_pleated shawl_cardigan bit_loafers steel_watch; cold: turtleneck wide_pleated coat bit_loafers belt""",
    },
    "coastal": {
        "womenswear": """
            hot: linen_shirt linen_pants sandals straw_bag; hot: tank linen_pants sandals straw_bag; hot: shirt_dress sandals straw_bag
            hot: tshirt wide_trousers sandals belt; hot: linen_shirt linen_pants sandals clutch; hot: waistcoat linen_pants sandals; hot: maxi_dress mules straw_bag
            hot: linen_shirt tailored_shorts espadrilles straw_bag
            hot: tank maxi_skirt sandals bag
            mild: knit jeans loafers straw_bag; mild: longsleeve linen_pants loafers belt straw_bag; mild: vneck_knit jeans loafers
            mild: shirt wide_trousers loafers tote; mild: tshirt wide_trousers jacket sneakers shoulder_bag; mild: cable_knit wide_trousers loafers belt shoulder_bag
            mild: cable_knit jeans clogs tote; mild: tshirt wide_trousers blazer loafers tote
            cold: turtleneck wide_trousers peacoat sneakers; cold: turtleneck trousers coat boots scarf belt; cold: knit wide_trousers coat loafers beanie bag
            cold: half_zip chinos jacket sneakers cap tote; cold: cable_knit wide_trousers coat sneakers tote
            mild: tank linen_pants kimono sandals straw_bag; mild: maxi_dress kimono espadrilles""",
    },
    "tomboy_chic": {
        "womenswear": """
            hot: tshirt pleated_trousers loafers belt; hot: tank cargo sneakers cap; hot: tank baggy_jeans loafers belt; hot: shirt tailored_shorts loafers tie
            mild: shirt pleated_trousers loafers belt; mild: vneck_knit wide_trousers loafers tie; mild: knit baggy_jeans sneakers bag
            mild: shirt baggy_jeans chunky_sneakers tie; mild: tshirt baggy_jeans blazer sneakers belt; mild: tshirt jeans denim_jacket sneakers
            mild: sweatshirt wide_trousers sneakers tote; mild: tshirt baggy_jeans track_jacket sneakers; mild: half_zip wide_trousers sneakers shoulder_bag
            mild: sweater_vest wide_trousers sneakers belt tote; mild: tank cargo leather_jacket chunky_sneakers cap
            cold: turtleneck pleated_trousers leather_jacket boots belt; cold: turtleneck baggy_jeans leather_jacket loafers
            cold: turtleneck wide_trousers coat loafers bag; cold: sweater_vest wide_trousers coat work_boots shoulder_bag
            mild: waistcoat wide_pleated bit_loafers steel_watch""",
    },
    "boho_chic": {
        "womenswear": """
            hot: linen_shirt linen_pants sandals necklace; hot: blouse maxi_skirt sandals straw_bag; hot: camisole linen_pants sandals straw_bag
            hot: off_shoulder ruffle_skirt sandals straw_bag; hot: off_shoulder linen_pants sandals wide_belt; hot: tank jeans sandals belt
            hot: ruffle_blouse maxi_skirt sandals straw_bag
            mild: ruffle_blouse flared_jeans boots wide_belt; mild: blouse flared_jeans clogs wide_belt; mild: ruffle_blouse ruffle_skirt knee_boots wide_belt bag
            mild: knit ruffle_skirt slouch_boots wide_belt; mild: maxi_dress leather_jacket slouch_boots; mild: longsleeve maxi_skirt suede_fringe boots necklace
            mild: tank flared_jeans suede_jacket boots necklace
            cold: turtleneck ruffle_skirt coat boots wide_belt; cold: knit maxi_skirt coat slouch_boots scarf; cold: turtleneck ruffle_skirt leather_jacket work_boots
            cold: knit maxi_skirt suede_jacket slouch_boots scarf; cold: knit flared_jeans coat boots crossbody
            mild: tank flared_jeans kimono boots necklace; mild: camisole linen_pants kimono sandals straw_bag; mild: camisole jeans kimono clogs wide_belt""",
    },
    "chic": {
        "womenswear": """
            hot: shirt tailored_shorts sandals belt; hot: tank wide_trousers sandals shoulder_bag; hot: camisole maxi_skirt sandals; hot: tank maxi_skirt sandals belt
            hot: tshirt wide_trousers sandals tote; hot: polo wide_trousers sneakers bag; hot: high_neck_tank maxi_skirt kitten_heels bag
            mild: longsleeve wide_trousers trench ballet_flats bag; mild: longsleeve jeans ballet_flats tote; mild: turtleneck jeans trench heels bag
            mild: tank pleated_skirt cardigan ballet_flats bag; mild: knit maxi_skirt kitten_heels beret bag; mild: shirt baggy_jeans loafers shoulder_bag
            mild: tshirt jeans blazer loafers belt; mild: longsleeve wide_trousers kitten_heels silk_scarf bag; mild: blouse maxi_skirt heels beret
            cold: turtleneck wide_trousers coat loafers bag; cold: knit pencil_skirt coat knee_boots tights; cold: turtleneck mini_skirt coat knee_boots tights
            cold: longsleeve jeans coat heeled_boots scarf""",
    },
    "mob_wife": {
        "womenswear": """
            hot: tank wide_trousers heels wide_belt; hot: lace_cami maxi_skirt heels clutch; hot: camisole pencil_skirt heels sunglasses
            hot: high_neck_tank maxi_skirt mules bag; hot: mini_dress heels silk_scarf bag; hot: slip_dress heels earrings
            mild: mini_dress blazer heels belt; mild: turtleneck wide_trousers blazer heels belt; mild: blouse mini_skirt heels tights earrings
            mild: bodysuit wide_trousers leather_jacket heels sunglasses; mild: blouse slim_jeans leather_jacket heels bag; mild: tank pencil_skirt leather_jacket heels
            cold: mini_dress fur_coat knee_boots tights sunglasses; cold: turtleneck slim_jeans fur_coat heeled_boots bag
            cold: turtleneck pencil_skirt fur_coat knee_boots gloves; cold: turtleneck wide_trousers fur_coat heeled_boots belt
            cold: turtleneck mini_skirt leather_jacket knee_boots tights; cold: slip_dress fur_coat knee_boots gloves bag""",
    },
    "frugal_chic": {
        "womenswear": """
            hot: linen_shirt maxi_skirt sandals belt straw_bag; hot: tshirt pleated_trousers sneakers; hot: high_neck_tank wide_trousers sneakers belt
            hot: shirt linen_pants sandals tote; hot: tshirt linen_pants sandals belt
            mild: knit chinos loafers belt; mild: tshirt jeans blazer loafers belt bag; mild: camisole wide_trousers blazer sneakers belt
            mild: tshirt wide_trousers cardigan sneakers bag; mild: tshirt jeans cardigan ballet_flats tote; mild: longsleeve pleated_trousers loafers bag
            mild: shirt wide_trousers court_sneakers bag; mild: sweater_vest trousers boots silk_scarf shoulder_bag; mild: vneck_knit wide_trousers loafers belt
            cold: turtleneck wide_trousers coat loafers bag; cold: knit jeans suede_jacket court_sneakers scarf; cold: knit wide_trousers coat boots bag
            cold: turtleneck jeans coat boots scarf""",
    },
    "romantic": {
        "womenswear": """
            hot: blouse maxi_skirt kitten_heels bag; hot: camisole ruffle_skirt sandals straw_bag; hot: ruffle_dress sandals straw_bag
            hot: off_shoulder jeans sandals clutch; hot: lace_cami maxi_skirt sandals necklace; hot: camisole ruffle_mini ballet_flats
            mild: camisole pleated_skirt cardigan ballet_flats bag; mild: ruffle_blouse maxi_skirt boots belt; mild: blouse mini_skirt ballet_flats bag
            mild: ruffle_blouse jeans kitten_heels necklace; mild: knit maxi_skirt kitten_heels bag; mild: lace_cami jeans cardigan ballet_flats
            mild: ruffle_blouse wide_trousers kitten_heels bag; mild: lace_cami ruffle_skirt cardigan knee_boots necklace
            cold: turtleneck maxi_skirt coat boots scarf; cold: cable_knit ruffle_skirt coat knee_boots; cold: knit pleated_skirt coat boots scarf bag
            cold: turtleneck wide_trousers coat boots bag; cold: turtleneck mini_skirt coat knee_boots tights scarf; cold: knit jeans coat boots bag""",
    },
    "dark_academia": {
        "womenswear": """
            hot: polo tailored_shorts loafers belt; hot: shirt tailored_shorts loafers bag; hot: tank wide_trousers loafers belt; hot: tshirt wide_trousers oxfords messenger_bag
            hot: waistcoat tailored_shorts loafers silk_scarf; hot: blouse maxi_skirt oxfords
            mild: turtleneck pleated_trousers boots belt; mild: turtleneck maxi_skirt cardigan boots shoulder_bag; mild: shirt wide_trousers blazer boots belt
            mild: sweater_vest baggy_jeans loafers messenger_bag; mild: vneck_knit wide_trousers loafers tie belt; mild: ruffle_blouse maxi_skirt boots bag
            mild: waistcoat pleated_skirt loafers tie tights; mild: knit pleated_trousers loafers belt; mild: sweater_vest pleated_trousers oxfords eyeglasses
            cold: turtleneck wide_trousers coat boots scarf; cold: turtleneck maxi_skirt coat boots bag; cold: vneck_knit pleated_trousers coat loafers scarf
            cold: waistcoat wide_trousers coat oxfords tie; cold: cable_knit pleated_skirt coat knee_boots beret; cold: turtleneck mini_skirt blazer knee_boots tights""",
    },
}


def _read(text: str, section: str = "") -> list[tuple[str, tuple[str, ...]]]:
    looks = (part.split(":") for line in text.splitlines() for part in line.split(";") if ":" in part)
    return [(season.strip(), tuple(t for t in types.split() if not (section == "menswear" and t in BAGS))) for season, types in looks]


LOOKS = {style: {fit: _read(text, fit) for fit, text in by_fit.items()} for style, by_fit in _LOOKS.items()}


def season(weather, picked: str | None = None) -> str:
    """Without a forecast nothing is known: the in-between looks suit most days. So do they in a picked autumn: the
    weather rules add the jacket."""
    if picked == "autumn":
        return "mild"
    if weather is None:
        return "mild"
    return "hot" if weather.temp_c >= 24 else "cold" if weather.temp_c <= 12 else "mild"


def _usable(req):
    """Whether a type may be shown for this request: weather, occasion, section and what the person rules out."""
    from .wardrobe_first import type_ok  # it imports the catalogues that import us

    banned = taste.avoided(req) | (MENSWEAR_BLOCK if req.fit != "womenswear" else set())
    return lambda t: t not in banned and type_ok(t, req)


def _pieces(style: str, req, ok, rng: random.Random) -> str:
    from .fallback import WARDROBE, _allowed

    out = []
    for slot, pool in WARDROBE[style].items():
        types = list(dict.fromkeys(p[0] for p in pool if _allowed(p, req) and ok(p[0])))
        out += rng.sample(types, min(2, len(types)))
    return ", ".join(out)


def prompt_line(req, rng: random.Random | None = None) -> str:
    """The looks of this request's styles, for the stylist. Not in wardrobe mode: there the person's clothes lead."""
    if req.wardrobe:
        return ""
    rng = rng or random.Random()
    ok, now = _usable(req), season(req.weather, req.season)
    section = "womenswear" if req.fit == "womenswear" else "menswear"  # without a section: what everyone wears
    show = lambda t: drawn(t, req)  # noqa: E731
    looks, loose = [], []
    for style in req.style_mix:
        fits = [types for when, types in LOOKS.get(style, {}).get(section, []) if when == now and all(map(ok, types))]
        if fits:
            looks += [(style, types) for types in rng.sample(fits, min(SHOWN, len(fits)))]
        elif pieces := _pieces(style, req, ok, rng):
            loose.append((style, ", ".join(dict.fromkeys(show(t) for t in pieces.split(", ")))))
    lines = []
    if looks:
        lead = [x for x in looks if x[0] == req.style_mix[0]]
        rest = [x for x in looks if x[0] != req.style_mix[0]]
        picked = (lead + rest)[:SHOWN] if not rest or not lead else lead[: SHOWN - 1] + rng.sample(rest, 1)
        lines.append("Looks people wear in this style (garment types only): "
                     + "; ".join(f"{s}: {' + '.join(dict.fromkeys(show(t) for t in types))}" for s, types in picked) + ".")
    if loose:
        lines.append("Pieces of this style to consider today: " + "; ".join(f"{s}: {p}" for s, p in loose) + ".")
    if lines:
        lines.append("Start each outfit from a DIFFERENT idea above and make it your own; the feeling, colours, weather and "
                     "preferences come first. Don't fall back on the style's most obvious outfit.")
    return "\n".join(lines)


assert all(t in GARMENTS for by in LOOKS.values() for looks in by.values() for _, types in looks for t in types)
