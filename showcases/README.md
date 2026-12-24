# Pictures made with dstack

These come from earlier work. The [demos on the website](https://vamsiramakrishnan.github.io/dstack/#demos) are the ones to open and try. Google's Nano Banana 3 painted the pictures on this page, and dstack prepared, compared and checked them.

## Covers and series

Eight covers of one series. Every title stands partly behind the person or the cloth.

![Eight magazine covers named Hush, Bloom, Sol, Still, Drift, Glow, Sigh and Ache](images/07_muse_8plate_editorial_series.jpg)

Each of these two covers keeps to two hues. `pixel-audit --preset chromatic-poster` measures that.

| Juice | Crush |
| --- | --- |
| ![A blood orange on cobalt blue under the word Juice](images/10_master_cover_juice.jpg) | ![A cut pomegranate on orange under the word Crush](images/11_master_cover_crush.jpg) |

Ideas are cheaper to compare on one sheet. `crop-cell` then cuts out the one that you keep.

| Nine ideas for a cover | Six pictures of one series |
| --- | --- |
| ![Nine small covers in a grid, from white fog to deep blue](images/09_collide_3x3_polar_contact_sheet.jpg) | ![Six dark photographs: a door frame on salt, flasks, a person in gauze, amber tea, a café at night and a caliper](images/12_living_darkroom_6plate_series.jpg) |

## One picture and what `perceive` reads from it

A camera covered in beadwork, the direction that each surface faces, and a mask of the camera. The maps line up with the picture, so code can light it again or protect a part of it.

| Picture | `--mode normals` | `--mode segment` |
| --- | --- | --- |
| ![A brass camera covered in blue, white and red beads](images/13_atelier_beaded_rangefinder.jpg) | ![The same camera in the colors of a normal map](images/15_nb3_perceive_3d_normals.jpg) | ![A white silhouette of the camera on black](images/16_nb3_perceive_segment_mask.png) |

## Move an object and repaint its light

The chrome ball moves. `rebake` then repaints its shadow, its reflection and the amber light on it, and compares the rest with the original. The top row shows type behind silk: pasted flat on the left, bent by the folds next to it.

![Two studies: type behind pink silk, and a chrome ball moved beside a vase](images/02_obsessive_optical_pass_rebake.jpg)

## Take a picture apart

`decompose` splits a flat cover into a clean background and separate layers, the see-through silk included. `svg-layer` asks for a drawing with live text and named layers instead of pixels.

![A cover split into background, letters, vase and silk, with a second picture edited by a sketch](images/03_nb3_decompose_svg_softmask.jpg)

## Nano Banana 3 beside version 2.1

The same prompts, with 2.1 in the top row and 3 below it. On the right, 2.1 paints a white background or a checkerboard, and 3 returns real transparency.

| Type, light and texture | Transparent backgrounds |
| --- | --- |
| ![Four pairs of pictures from the two versions](images/04_nb3_vs_nb21_benchmark.jpg) | ![An astrolabe and a blue jug cut out by both versions](images/05_nb3_native_rgba_features.jpg) |

## A painting with one wrong detail

A street in Provence in oil, with a man in a ruff who works on a laptop.

<img src="images/14_provencal_oil_anachronism.jpg" width="360" alt="An oil painting of a man in a ruff and black doublet with a laptop on a stone bench">

## How the demos used to look

| | |
| --- | --- |
| ![Three 3D stages and a deck](images/01_threejs_nb3_bridges.jpg) Silk in 3D, clay bake and the deck | ![Three posters named candidate X, Y and Z](images/06_visual_genome_blind_pinup.jpg) The posters of the blind comparison |
| ![Three studies of a painted running map and the finished page](images/17_image_first_web_transmutation.jpg) Saturday morning run, with the studies before it | ![The invoice demo in two layouts](images/18_operate_invoice_discrepancy.jpg) The invoice |
| ![A poster and its review notes](images/19_spec_review_loop.jpg) A written spec and a fresh reviewer | ![A reading page beside two covers](images/20_scoped_editorial_series.jpg) Scoped revisions across a series |
| ![Twelve frames of the eight covers in a dark gallery](images/08_muse_3d_exhibition_keyframes.jpg) The eight covers in a 3D gallery | ![A glass case with a model that passes a card to a gold machine](images/00_agents_cinema_3d.jpg) The evolution of agentic systems |
