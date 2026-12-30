# Blog covers (new look)

One 1200x675 PNG per post, named `<post id>.png`. Made with the generator in the project files
(`design/blog-covers-2027/gen-covers.js`, picture ideas in `IDEAS.md`).

Nothing here is live by itself. Two steps, both run by hand with the workflow "Blog covers":
1. `upload` copies these files to `wp-content/uploads/alt-covers/` on the host.
2. `enable` writes the flag file `alt-covers/enabled`; the plugin then swaps the card and article
   picture for any post that has a file there (includes/blog-covers-2027.php). `disable` removes the flag.

The share image (og:image) is never touched: it stays the old cover.
