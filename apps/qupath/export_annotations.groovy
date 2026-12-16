// Eval side: run headless on the agent's saved project (QuPath script -p <project.qpproj> this.groovy)
// to turn QuPath's binary .qpdata files into GeoJSON the scorer can read. Coordinates are
// level-0 pixels of the slide. Also writes the pixel size so the scorer can work in micrometers.
import qupath.lib.io.GsonTools
// The project's image entry names the OpenSlide reader; script mode does not load its native
// library on its own.
qupath.lib.images.servers.openslide.jna.OpenSlideLoader.tryToLoadQuietly()
def imageData = getCurrentImageData()
def name = getProjectEntry().getImageName()
def out = new File('/work/export'); out.mkdirs()
def objs = imageData.getHierarchy().getAnnotationObjects()
def gson = GsonTools.getInstance(true)
def fc = [type: 'FeatureCollection',
          pixel_size_um: imageData.getServer().getPixelCalibration().getAveragedPixelSizeMicrons(),
          image: name,
          // The image's command history (Workflow tab). Scripts run from QuPath's script editor
          // are not necessarily recorded here; the runner also scans QuPath's log.
          workflow: imageData.getHistoryWorkflow().getSteps().collect { it.getName() },
          features: objs.collect { com.google.gson.JsonParser.parseString(gson.toJson(it)) }]
new File(out, name + '.geojson').text = gson.toJson(fc)
println "exported ${objs.size()} annotations for ${name}"
