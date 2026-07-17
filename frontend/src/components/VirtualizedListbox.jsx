import { createContext, forwardRef, useContext } from "react";
import { FixedSizeList } from "react-window";

// Standard MUI pattern for virtualizing a large Autocomplete listbox
// (https://mui.com/material-ui/react-autocomplete/#virtualization), trimmed
// to fixed-height rows since every facet option row renders identically.
// Without this, "don't truncate the list, show every value" would mean
// mounting hundreds of checkbox rows at once — this keeps the DOM to only
// the ~8 rows actually visible, however many hundred options there are.

const ROW_HEIGHT = 40;
const MAX_VISIBLE_ROWS = 8;

const OuterElementContext = createContext({});

const OuterElementType = forwardRef((props, ref) => {
  const outerProps = useContext(OuterElementContext);
  return <div ref={ref} {...props} {...outerProps} />;
});

const VirtualizedListbox = forwardRef(function VirtualizedListbox(props, ref) {
  const { children, ...other } = props;
  const items = Array.isArray(children) ? children : [children];
  const itemCount = items.length;
  const height = Math.min(itemCount, MAX_VISIBLE_ROWS) * ROW_HEIGHT;

  return (
    <div ref={ref}>
      <OuterElementContext.Provider value={other}>
        <FixedSizeList
          height={height || ROW_HEIGHT}
          width="100%"
          itemSize={ROW_HEIGHT}
          itemCount={itemCount}
          outerElementType={OuterElementType}
          overscanCount={6}
        >
          {({ index, style }) => <div style={style}>{items[index]}</div>}
        </FixedSizeList>
      </OuterElementContext.Provider>
    </div>
  );
});

export default VirtualizedListbox;
