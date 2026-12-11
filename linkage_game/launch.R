# Launch The Unmatched on this computer.
#
# In RStudio or Positron: open this file, select everything (Ctrl+A, or
#                         Cmd+A on a Mac) and press Run. Source works too.
# From a terminal:        Rscript launch.R
#
# It builds the site, serves it from this computer only, and opens it in
# your browser. When you close the game's browser tab (or window), the
# launcher notices and stops by itself a few seconds later. You can also
# stop it at any time: press Stop (or Esc) in the console, or Ctrl+C in a
# terminal.
#
# Rscript launch.R --no-browser   builds and serves without opening a browser
#
# ---- Don't have the game on this computer yet? ------------------------------
# The game is shared in the MCH R User Group repository on GitHub, in the
# "26.12_Data Linkage Game" folder. No GitHub account is needed. First time only:
#
#   install.packages(c("knitr", "rmarkdown", "httpuv"))
#
# Then paste these lines into the R console (RStudio, Positron or plain R).
# They download the repository (about 35 MB) into your home folder, find this
# file in it and run it:
#
#   options(timeout = 600)   # allow up to 10 minutes for the download
#   zip <- tempfile(fileext = ".zip")
#   download.file("https://github.com/Dawn-Amos/MCH-R-User-Group/archive/refs/heads/main.zip", zip, mode = "wb")
#   unzip(zip, exdir = path.expand("~/MCH-R-User-Group"))
#   games <- list.files(path.expand("~/MCH-R-User-Group"), pattern = "^launch[.]R$", recursive = TRUE, full.names = TRUE)
#   source(games[file.exists(file.path(dirname(games), "game", "game.js"))][1])
#
# To play again later, run only the last two lines.

local({
  GRACE_SECONDS <- 6   # how long to wait after the last game tab closes

  # ---- Find the game folder (the one that holds _quarto.yml) ---------------
  script_dir <- function() {
    file_arg <- grep("^--file=", commandArgs(FALSE), value = TRUE)
    if (length(file_arg)) return(dirname(sub("^--file=", "", file_arg[1])))
    for (frame in rev(sys.frames())) {
      if (!is.null(frame$ofile)) return(dirname(frame$ofile))
    }
    # Run from the editor (select all, then Run): ask RStudio or Positron
    # which file is open.
    if (requireNamespace("rstudioapi", quietly = TRUE)) {
      open_file <- tryCatch(rstudioapi::getSourceEditorContext()$path,
                            error = function(e) "")
      if (length(open_file) == 1 && nzchar(open_file)) {
        return(dirname(path.expand(open_file)))
      }
    }
    NULL
  }
  candidates <- unique(c(script_dir(), getwd()))
  root <- candidates[file.exists(file.path(candidates, "_quarto.yml"))]
  if (!length(root)) {
    stop("Can't find the game folder. Open the folder that holds launch.R ",
         "and _quarto.yml, then run this file again.", call. = FALSE)
  }
  root <- normalizePath(root[1])

  # ---- Find Quarto ----------------------------------------------------------
  # On the PATH, or the copy that comes with RStudio or Positron.
  exe <- if (.Platform$OS.type == "windows") "quarto.exe" else "quarto"
  home <- Sys.getenv("HOME")
  local_apps <- Sys.getenv("LOCALAPPDATA")
  program_files <- Sys.getenv("ProgramFiles")
  places <- c(
    Sys.getenv("QUARTO_PATH"),
    Sys.which("quarto"),
    file.path(Sys.getenv("RSTUDIO_QUARTO"), exe),
    "/usr/share/positron/resources/app/quarto/bin/quarto",
    "/opt/Positron/resources/app/quarto/bin/quarto",
    "/Applications/Positron.app/Contents/Resources/app/quarto/bin/quarto",
    "/usr/lib/rstudio/resources/app/bin/quarto/bin/quarto",
    "/usr/lib/rstudio-server/bin/quarto/bin/quarto",
    "/Applications/RStudio.app/Contents/Resources/app/quarto/bin/quarto",
    "/Applications/quarto/bin/quarto",
    "/opt/quarto/bin/quarto",
    "/usr/local/bin/quarto",
    file.path(home, ".local", "bin", "quarto"),
    file.path(local_apps, "Programs", "Positron", "resources", "app",
              "quarto", "bin", exe),
    file.path(local_apps, "Programs", "Quarto", "bin", exe),
    file.path(program_files, "Positron", "resources", "app",
              "quarto", "bin", exe),
    file.path(program_files, "RStudio", "resources", "app", "bin",
              "quarto", "bin", exe),
    file.path(program_files, "Quarto", "bin", exe)
  )
  places <- places[nzchar(places) & file.exists(places) & !dir.exists(places)]
  if (!length(places)) {
    stop("Quarto isn't installed, or R can't find it. Install it from ",
         "https://quarto.org/docs/get-started/ and run this file again.",
         call. = FALSE)
  }
  quarto <- places[1]

  # ---- R packages the launcher needs ----------------------------------------
  # knitr and rmarkdown build the pages; httpuv serves them.
  needed <- c("knitr", "rmarkdown", "httpuv")
  missing <- needed[!vapply(needed, requireNamespace, logical(1), quietly = TRUE)]
  if (length(missing)) {
    stop("Install the missing R package(s) first, then run this file again:\n",
         "  install.packages(c(",
         paste0('"', missing, '"', collapse = ", "), "))", call. = FALSE)
  }

  # ---- Build the site ---------------------------------------------------------
  message("Building The Unmatched from ", root)
  message("This takes a minute or so.")
  old <- setwd(root)
  on.exit(setwd(old), add = TRUE)
  status <- system2(quarto, "render")
  if (!identical(status, 0L)) {
    stop("Quarto stopped with an error (status ", status, "). ",
         "The messages above say why.", call. = FALSE)
  }
  # Forward slashes everywhere, so the path check below also works on Windows
  site <- normalizePath(file.path(root, "_site"), winslash = "/")

  # ---- Serve it, and watch for the browser ----------------------------------
  # Each page the launcher serves gets one extra line that keeps a small
  # connection open to the launcher. When the last game tab closes, the
  # connection drops, and the launcher stops. The line is added as the page
  # is sent; no file on disk changes.
  WATCH_PATH <- "/__launcher"
  watch_script <- paste0(
    '<script>(function(){var n=0;function c(){try{var s=new WebSocket(',
    '(location.protocol==="https:"?"wss://":"ws://")+location.host+"',
    WATCH_PATH, '");s.onopen=function(){n=0};s.onclose=function(){',
    'if(++n<=5)setTimeout(c,1000)}}catch(e){}}c()})();</script>')
  types <- c(
    html = "text/html; charset=utf-8", js = "text/javascript; charset=utf-8",
    mjs = "text/javascript; charset=utf-8", css = "text/css; charset=utf-8",
    json = "application/json", map = "application/json",
    csv = "text/csv; charset=utf-8", txt = "text/plain; charset=utf-8",
    r = "text/plain; charset=utf-8", svg = "image/svg+xml",
    png = "image/png", jpg = "image/jpeg", gif = "image/gif",
    ico = "image/x-icon", woff = "font/woff", woff2 = "font/woff2",
    ttf = "font/ttf", wasm = "application/wasm", xml = "application/xml"
  )
  reply <- function(status, type, body) {
    list(status = status, body = body,
         headers = list("Content-Type" = type, "Cache-Control" = "no-cache"))
  }
  not_found <- function() reply(404L, types[["txt"]], "Not found")

  state <- new.env()
  state$open <- 0L          # game tabs connected right now
  state$seen <- FALSE       # has any tab connected yet?
  state$last_closed <- NULL

  app <- list(
    call = function(req) {
      path <- utils::URLdecode(req$PATH_INFO)
      file <- file.path(site, path)
      if (dir.exists(file)) file <- file.path(file, "index.html")
      if (!file.exists(file)) return(not_found())
      file <- normalizePath(file, winslash = "/")
      inside <- startsWith(tolower(file), tolower(paste0(site, "/")))
      if (!inside) return(not_found())
      ext <- tolower(tools::file_ext(file))
      type <- if (ext %in% names(types)) types[[ext]] else "application/octet-stream"
      body <- readBin(file, "raw", file.size(file))
      if (ext == "html") {
        page <- rawToChar(body)
        Encoding(page) <- "UTF-8"
        end <- regexpr("</body>(?![\\s\\S]*</body>)", page, perl = TRUE)
        page <- if (end > 0) {
          paste0(substr(page, 1, end - 1), watch_script,
                 substr(page, end, nchar(page)))
        } else {
          paste0(page, watch_script)
        }
        body <- charToRaw(enc2utf8(page))
      }
      reply(200L, type, body)
    },
    onWSOpen = function(ws) {
      if (!identical(ws$request$PATH_INFO, WATCH_PATH)) {
        ws$close()
        return(invisible())
      }
      state$open <- state$open + 1L
      state$seen <- TRUE
      ws$onClose(function() {
        state$open <- state$open - 1L
        state$last_closed <- Sys.time()
      })
    }
  )

  port <- httpuv::randomPort(host = "127.0.0.1")
  server <- httpuv::startServer("127.0.0.1", port, app)
  on.exit(httpuv::stopServer(server), add = TRUE)
  url <- sprintf("http://127.0.0.1:%d/", port)

  message("\nThe Unmatched is running at ", url)
  message("Close the game's browser tab to stop it, or press Stop (or Esc) ",
          "here, or Ctrl+C in a terminal.")
  if (!"--no-browser" %in% commandArgs(trailingOnly = TRUE)) {
    utils::browseURL(url)
  }

  repeat {
    httpuv::service(250)
    idle <- state$seen && state$open == 0L &&
      difftime(Sys.time(), state$last_closed, units = "secs") > GRACE_SECONDS
    if (idle) break
  }
  message("The game's browser tab was closed. The Unmatched has stopped.")
  invisible(TRUE)
})
