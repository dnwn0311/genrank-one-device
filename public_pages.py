"""Extend the verified data reader with URL handling for the research tools."""
import plates
import view_continuity
import view_directory
import view_scope
import view_trial


def routes(site):
    paths = plates.routes(site)
    paths.update({"/continuity": None, "/continuity/check": None, "/directory": None})
    paths[view_trial.PATH] = None
    paths.update({"/topics/" + k: k for k in view_directory.topics(site)})
    paths.update(view_directory.model_routes(site["devices"]))
    return paths


def body(site, path):
    if path == view_trial.PATH:
        return view_trial.page(site)
    if path == "/continuity/check":
        return view_scope.page(site)
    if path == "/continuity":
        return view_continuity.page(site)
    if path == "/directory":
        return view_directory.page(site)
    if path.startswith("/topics/"):
        topic = path.removeprefix("/topics/")
        return view_directory.page(site, topic) if topic in view_directory.topics(site) else None
    if path.startswith("/models/"):
        slug = path.split("/", 3)[2]
        if slug not in site["devices"]:
            return None
        model = view_directory.model_routes({slug: site["devices"][slug]}).get(path)
        return view_directory.model(site, *model) if model else None
    return plates.body(site, path)
