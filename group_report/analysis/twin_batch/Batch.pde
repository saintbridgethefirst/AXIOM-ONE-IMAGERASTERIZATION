/**
 * @brief Headless batch driver for the group report (not part of the twin).
 * Reads batch_jobs.json: a list of jobs, each a sheet (PNG at 1 px/mm and its
 * centre in world mm), model changes, scan settings and a repeat count. Runs
 * every repeat in fast mode and writes each scan (dashboard CSV + true pose)
 * to the job's folder. It changes no twin behaviour: it only sets parameters
 * the twin already has and calls its own scan functions.
 */
class Batch_c {
  JSONArray jobs;
  int job = -1, rep = 0;
  boolean active = false;
  String outRoot;

  Batch_c() {
    File f = new File(sketchPath("batch_jobs.json"));
    if (!f.exists()) return;
    JSONObject root = loadJSONObject(f.getAbsolutePath());
    jobs = root.getJSONArray("jobs");
    outRoot = root.getString("out");
    active = true;
  }

  void step() {
    if (!active) return;
    if (job >= 0 && simulator.simRunPending) return;           // a scan is running
    if (job >= 0) {
      JSONObject j = jobs.getJSONObject(job);
      String dir = outRoot + "/" + j.getString("name");
      writeScanCsv(dir + "/rep" + nf(rep, 2) + ".csv", simulator.controller.scan_log, true,
        "batch job " + j.getString("name") + " rep " + rep + "; model " + simulator.activeModel.describe()
        + "; scan " + simulator.controller.config.describe());
      rep++;
      if (rep < j.getInt("reps")) { simulator.beginSimRun(); return; }
    }
    job++;
    rep = 0;
    if (job >= jobs.size()) { println("BATCH DONE"); active = false; exit(); return; }
    JSONObject j = jobs.getJSONObject(job);
    ModelParameters_c p = calibratedModel();
    p.name = "Calibrated + " + j.getString("name");
    if (j.hasKey("sigma")) p.sensorFootprintSigmaMm = j.getFloat("sigma");
    if (j.hasKey("delay")) p.sensorDelayMs = j.getInt("delay");
    if (j.hasKey("gain")) p.motorGainMmPerSPerPwm = j.getFloat("gain");
    simulator.calibrated = p;
    simulator.activeModel = p;
    simulator.robot.setModel(p);
    simulator.fastForward = true;
    simulator.repeatsRemaining = 0;
    PImage img = loadImage(j.getString("surface"));
    JSONObject settings = j.getJSONObject("settings");
    randomSeed(1000 + job);
    simulator.installSheet(img, j.getFloat("offx"), j.getFloat("offy"), settings, j.getString("name"));
    println("JOB " + j.getString("name") + " " + p.describe());
  }
}
