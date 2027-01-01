# TobyMap

An accessible map of the world for blind and partially sighted people.

You move around the map step by step. You hear where you are, what you are crossing and what is near, using a screen reader, Braille and spatial sound. Sighted and partially sighted users see the same map drawn on a globe.

TobyMap comes as a Windows desktop application and a web application, both built from one shared Python core.

## Status

* Web version: https://chessel85.github.io/TobyMap/ runs in Firefox, Chrome and Edge. On the first visit it offers to download the World pack, about 1.2 GB, which the browser then keeps.
* Windows version: the installer and the portable zip are on the [releases page](https://github.com/Chessel85/TobyMap/releases).

## Documents

* [Requirements catalogue](docs/design/requirements%20catalogue.md)
* [User experience description](docs/design/user%20experience%20description.md)
* [Architecture](docs/design/architecture.md)
* [Implementation plan](docs/design/implementation%20plan.md)
* [Data sources](docs/design/data%20sources.md)
* [Phase 0 task list](docs/plan/phase-0.md)
* [Spike S5 findings: the globe, the accessible window and the installer](docs/spikes/S5-globe-shell-installer.md)
* [Developer set-up](docs/developer/setup.md)

## Licences

* The code is licensed under the GNU General Public License, version 3. See [LICENSE](LICENSE).
* The map data packs contain data from OpenStreetMap and its contributors, under the Open Database Licence (ODbL), and from the other sources listed in the data sources document.
