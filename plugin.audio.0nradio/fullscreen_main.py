import sys

args = sys.argv[1:]
if args and args[0] == "stations":
    from resources.lib.tiles import main
    main()
else:
    from resources.lib.fullscreen import main
    main(args)
