// Snapshot builder (apps/qupath/build_measure_snapshot.sh): a QuPath project at
// /project holding the slide(s) mounted in /slides (one per task snapshot; several, sorted by name,
// for a practice project), read with OpenSlide and with the image type already set to H&E, so
// the agent's QuPath opens it without the "Set image type" dialog. No annotations.
// Run headless: QuPath script make_project.groovy
import qupath.lib.projects.Projects
import qupath.lib.images.ImageData
import java.awt.image.BufferedImage

def slides = new File('/slides').listFiles().findAll { it.name.endsWith('.tif') }.sort { it.name }
assert slides.size() >= 1 : "no slide in /slides"
def dir = new File('/project')
assert !new File(dir, 'project.qpproj').exists() : 'project already exists'
def project = Projects.createProject(dir, BufferedImage)
// Script mode does not load OpenSlide's native library on its own.
assert qupath.lib.images.servers.openslide.jna.OpenSlideLoader.tryToLoadQuietly()
for (slide in slides) {
    def support = new qupath.lib.images.servers.openslide.OpenslideServerBuilder().checkImageSupport(slide.toURI())
    def entry = project.addImage(support.builders.get(0))
    entry.setImageName(slide.name)
    def imageData = entry.readImageData()
    imageData.setImageType(ImageData.ImageType.BRIGHTFIELD_H_E)
    entry.saveImageData(imageData)
    project.syncChanges()
    def cal = imageData.getServer().getPixelCalibration()
    println "project ok: ${slide.name} ${imageData.getServer().getWidth()}x${imageData.getServer().getHeight()} px ${cal.getAveragedPixelSizeMicrons()} um"
}
