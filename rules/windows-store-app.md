# The store-style Claude app on Windows

This PC has the store-style (packaged, MSIX) Claude app. The installer adds this file only where it finds that app.

- When a shell that this app starts writes under AppData, the write goes into a private copy that belongs to the app. A program outside the app does not see what the shell wrote there.
- From that shell, install nothing under AppData.
- When another program must see a file or tool under AppData, start the install or the change another way, outside the app.
