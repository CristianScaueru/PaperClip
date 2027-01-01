# PaperClip

A small, self-hosted note-taking app inspired by Notion.

PaperClip aims to provide a simple place to write and organize notes while keeping control of your data on infrastructure you own.

## Project status

This project is at the concept stage. The repository currently contains this README only; there is no runnable application, deployment configuration, or test suite yet. Features below describe the proposed direction, not existing functionality.

## What we want to build

A lightweight web app for personal notes, ideas, and everyday documentation. The focus is a straightforward writing experience and easy self-hosting.

### Proposed first version

- Create, edit, and delete notes.
- Format note content with headings, lists, links, and basic text styling.
- Organize notes into pages or folders.
- Search notes by title and content.
- Save notes persistently across restarts.
- Run the app on your own server with documented setup and backup steps.

The initial scope is personal note-taking. Advanced databases, real-time collaboration, and integrations can be considered later.

## Self-hosting goals

The intended deployment should be small and easy to maintain, with:

- A browser-based interface.
- Persistent storage under the operator's control.
- A documented way to back up and restore notes.
- A simple installation process, ideally using containers.
- Authentication before the app is made available beyond a trusted local environment.

The technology stack, storage format, and deployment method have not been selected.

## Getting started

There is no app to install or run yet. To obtain the project documentation:

```sh
git clone https://github.com/CristianScaueru/PaperClip.git
cd PaperClip
```

Development and self-hosting commands will be added when the application is implemented.

## Next steps

1. Choose the smallest suitable frontend, backend, and storage stack.
2. Build the core note creation, editing, and persistence flow.
3. Add organization and search.
4. Add access control, deployment configuration, and backup instructions.
5. Verify that notes survive restarts and can be restored from a backup.

## Contributing

Ideas and contributions are welcome through repository issues and pull requests. Keep proposals focused on simple note-taking and practical self-hosting.

## License

No license has been selected yet.
