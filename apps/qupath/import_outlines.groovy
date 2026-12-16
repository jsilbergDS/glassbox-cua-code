// Lesion-measurement snapshots (apps/qupath/build_measure_snapshot.sh; case_studies/qupath/job.py):
// adds the expert metastasis outlines to every image of the project at /project, as locked polygon
// annotations of class Tumor, and saves each image. /work/outlines.json maps image name ->
// list of polygons ([[x, y], ...] in level-0 pixels), written on the eval side from the CAMELYON17
// XML (Tumor group only; Exclusion regions are not imported). The outlines are part of the task:
// the agent measures them, it does not have to find tumor.
// Run headless: QuPath script -p /project/project.qpproj import_outlines.groovy (runs once per image)
import qupath.lib.objects.PathObjects
import qupath.lib.objects.classes.PathClass
import qupath.lib.roi.ROIs
import qupath.lib.regions.ImagePlane
import qupath.lib.io.GsonTools

qupath.lib.images.servers.openslide.jna.OpenSlideLoader.tryToLoadQuietly()
def all = GsonTools.getInstance().fromJson(new File('/work/outlines.json').text, Map)
def imageData = getCurrentImageData()
def name = getProjectEntry().getImageName()
def polys = all[name]
assert polys != null : "no outlines for ${name}"
def hier = imageData.getHierarchy()
assert hier.getAnnotationObjects().isEmpty() : "${name} already has annotations"
def plane = ImagePlane.getDefaultPlane()
// QuPath's GUI color for its built-in Tumor class (script mode would otherwise derive one from the name).
def tumor = PathClass.fromString('Tumor', qupath.lib.common.ColorTools.packRGB(200, 0, 0))
def objs = polys.collect { poly ->
    def xs = poly.collect { it[0] as double } as double[]
    def ys = poly.collect { it[1] as double } as double[]
    def o = PathObjects.createAnnotationObject(ROIs.createPolygonROI(xs, ys, plane), tumor)
    o.setLocked(true)
    o
}
hier.addObjects(objs)
getProjectEntry().saveImageData(imageData)
println "imported ${objs.size()} outlines for ${name}"
